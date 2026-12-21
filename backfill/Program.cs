
using Microsoft.Data.Sqlite;
using System.Globalization;
using System.Text.Json;

string databasePath =
    Environment.GetEnvironmentVariable("GEOMAG_DB_PATH")
    ?? "geomag.db";

const string dataType = "adjusted";

var start = new DateTime(
    2026, 10, 1, 0, 0, 0, DateTimeKind.Utc);

var end = new DateTime(
    2026, 11, 23, 0, 0, 0, DateTimeKind.Utc);

string[] stations = ["BOU", "BRW", "SJG"];
string[] elements = ["X", "Y", "Z", "F"];

using var http = new HttpClient
{
    Timeout = TimeSpan.FromSeconds(90)
};

using var db = new SqliteConnection(
    new SqliteConnectionStringBuilder
    {
        DataSource = databasePath,
        Mode = SqliteOpenMode.ReadWrite
    }.ToString());

db.Open();

int totalInserted = 0;
int totalMissing = 0;
int totalIncomplete = 0;
int totalErrors = 0;

foreach (string station in stations)
{
    Console.WriteLine($"\n=== {station} ===");

    var existing = new HashSet<DateTime>();

    using (var cmd = db.CreateCommand())
    {
        cmd.CommandText = """
            SELECT TimestampUtc
            FROM GeomagReadings
            WHERE StationCode = $station
              AND DataType = $type
              AND TimestampUtc >= $start
              AND TimestampUtc < $end
            """;

        cmd.Parameters.AddWithValue("$station", station);
        cmd.Parameters.AddWithValue("$type", dataType);
        cmd.Parameters.AddWithValue("$start",
            start.ToString("yyyy-MM-ddTHH:mm:ssZ"));
        cmd.Parameters.AddWithValue("$end",
            end.ToString("yyyy-MM-ddTHH:mm:ssZ"));

        using var reader = cmd.ExecuteReader();

        while (reader.Read())
        {
            existing.Add(DateTime.Parse(
                reader.GetString(0),
                CultureInfo.InvariantCulture,
                DateTimeStyles.AssumeUniversal |
                DateTimeStyles.AdjustToUniversal));
        }
    }

    int stationMissing = 0;
    int stationInserted = 0;
    int stationIncomplete = 0;

    for (var day = start.Date;
         day < end;
         day = day.AddDays(1))
    {
        var from = day < start ? start : day;
        var to = day.AddDays(1) > end
            ? end : day.AddDays(1);

        var missing = new HashSet<DateTime>();

        for (var t = from; t < to; t = t.AddMinutes(1))
        {
            if (!existing.Contains(t))
                missing.Add(t);
        }

        if (missing.Count == 0)
            continue;

        stationMissing += missing.Count;

        string url =
            "https://geomag.usgs.gov/ws/data/?" +
            $"id={station}" +
            $"&starttime={from:yyyy-MM-ddTHH:mm:ssZ}" +
            $"&endtime={to.AddMinutes(-1):yyyy-MM-ddTHH:mm:ssZ}" +
            "&elements=X,Y,Z,F" +
            "&sampling_period=60" +
            $"&type={dataType}" +
            "&format=json";

        try
        {
            using var response = await GetWithRetryAsync(http, url);

            using var document = JsonDocument.Parse(
                await response.Content.ReadAsStringAsync());

            var root = document.RootElement;
            var times = root.GetProperty("times");
            var series = root.GetProperty("values");

            var measurements =
                new Dictionary<string, JsonElement>();

            foreach (var element in series.EnumerateArray())
            {
                var id = element.GetProperty("id").GetString();

                if (id != null && elements.Contains(id))
                {
                    measurements[id] =
                        element.GetProperty("values");
                }
            }

            // Require all four component series.
            if (elements.Any(e => !measurements.ContainsKey(e)))
                throw new Exception(
                    "Response is missing a required component series.");

            foreach (string element in elements)
            {
                if (measurements[element].GetArrayLength()
                    != times.GetArrayLength())
                {
                    throw new Exception(
                        $"Unexpected array length for {element}.");
                }
            }

            int insertedToday = 0;
            int incompleteToday = 0;

            using var transaction = db.BeginTransaction();

            for (int i = 0; i < times.GetArrayLength(); i++)
            {
                var timestamp = DateTime.Parse(
                    times[i].GetString()!,
                    CultureInfo.InvariantCulture,
                    DateTimeStyles.AssumeUniversal |
                    DateTimeStyles.AdjustToUniversal);

                if (!missing.Contains(timestamp))
                    continue;

                var values = new Dictionary<string, double?>();
                bool hasAnyValue = false;

                foreach (string element in elements)
                {
                    var value = measurements[element][i];

                    if (value.ValueKind == JsonValueKind.Number &&
                        value.TryGetDouble(out double number) &&
                        double.IsFinite(number))
                    {
                        values[element] = number;
                        hasAnyValue = true;
                    }
                    else
                    {
                        values[element] = null;
                    }
                }

                // Skip timestamps with no valid measurements.
                if (!hasAnyValue)
                {
                    incompleteToday++;
                    continue;
                }

                using var cmd = db.CreateCommand();
                cmd.Transaction = transaction;

                cmd.CommandText = """
                    INSERT OR IGNORE INTO GeomagReadings
                    (StationCode, TimestampUtc, DataType,
                    X, Y, Z, F)
                    VALUES
                    ($station, $timestamp, $type,
                    $x, $y, $z, $f)
                    """;

                cmd.Parameters.AddWithValue("$station", station);
                cmd.Parameters.AddWithValue(
                    "$timestamp",
                    timestamp.ToString("yyyy-MM-ddTHH:mm:ssZ"));
                cmd.Parameters.AddWithValue("$type", dataType);

                foreach (string element in elements)
                {
                    cmd.Parameters.AddWithValue(
                        "$" + element.ToLowerInvariant(),
                        values[element].HasValue
                            ? (object)values[element]!.Value
                            : DBNull.Value);
                }

                insertedToday += cmd.ExecuteNonQuery();

            }

            transaction.Commit();

            stationInserted += insertedToday;
            stationIncomplete += incompleteToday;

            Console.WriteLine(
                $"{day:yyyy-MM-dd}: " +
                $"Missing={missing.Count}, " +
                $"Inserted={insertedToday}, " +
                $"Incomplete={incompleteToday}");
        }
        catch (Exception ex)
        {
            totalErrors++;
            Console.WriteLine(
                $"{day:yyyy-MM-dd}: ERROR: {ex.Message}");
        }

        await Task.Delay(250);
    }

    totalMissing += stationMissing;
    totalInserted += stationInserted;
    totalIncomplete += stationIncomplete;

    Console.WriteLine($"\n{station} summary:");
    Console.WriteLine($"Missing:    {stationMissing}");
    Console.WriteLine($"Inserted:   {stationInserted}");
    Console.WriteLine($"Incomplete: {stationIncomplete}");
}

Console.WriteLine("\n=== FINAL RECOVERY REPORT ===");
Console.WriteLine($"Missing before recovery: {totalMissing}");
Console.WriteLine($"Records inserted:        {totalInserted}");
Console.WriteLine($"Incomplete responses:    {totalIncomplete}");
Console.WriteLine($"API/day errors:          {totalErrors}");

static async Task<HttpResponseMessage> GetWithRetryAsync(
    HttpClient http,
    string url)
{
    const int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++)
    {
        var response = await http.GetAsync(url);

        if (response.IsSuccessStatusCode)
            return response;

        Console.WriteLine(
            $"HTTP {(int)response.StatusCode} " +
            $"(attempt {attempt}/{maxAttempts})");

        if (attempt == maxAttempts)
        {
            response.EnsureSuccessStatusCode();
        }

        response.Dispose();

        await Task.Delay(TimeSpan.FromSeconds(attempt * 5));
    }

    throw new Exception("Maximum retry attempts exceeded.");
}
