using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using SirThaddeus.Agent.Search;

if (args.Length < 2)
{
    Console.Error.WriteLine("usage: current-datetime-coverage <en-US.jsonl> <partition> [--reveal]");
    return 2;
}

var datasetPath = Path.GetFullPath(args[0]);
var partition = args[1];
var reveal = args.Contains("--reveal", StringComparer.Ordinal);
var disclosed = new HashSet<string>(StringComparer.Ordinal)
{
    "47", "85", "86", "127", "128", "197", "229", "230", "271", "311"
};

var counts = new Dictionary<string, int>(StringComparer.Ordinal)
{
    ["rows"] = 0,
    ["positives"] = 0,
    ["date_positives"] = 0,
    ["time_positives"] = 0,
    ["true_activations"] = 0,
    ["misses"] = 0,
    ["negatives"] = 0,
    ["false_activations"] = 0,
    ["excluded_disclosed"] = 0
};
var selectedHashes = new List<string>();
var failureRows = new List<object>();

foreach (var line in File.ReadLines(datasetPath, Encoding.UTF8))
{
    using var document = JsonDocument.Parse(line);
    var root = document.RootElement;
    if (!string.Equals(root.GetProperty("partition").GetString(), partition, StringComparison.Ordinal))
        continue;

    var id = root.GetProperty("id").GetString() ?? "";
    var intent = root.GetProperty("intent").GetString() ?? "";
    var utterance = root.GetProperty("utt").GetString() ?? "";
    var annotated = root.GetProperty("annot_utt").GetString() ?? "";
    if ((partition is "dev" or "test") && intent == "datetime_query" && disclosed.Contains(id))
    {
        counts["excluded_disclosed"]++;
        continue;
    }

    counts["rows"]++;
    var kind = ClassifyTarget(intent, utterance, annotated);
    var positive = kind is "current_date" or "local_time";
    var deterministic = DeterministicUtilityEngine.TryMatch(utterance);
    var inlineCurrentDateTime = deterministic is not null &&
        (deterministic.Result.Category.Equals("date", StringComparison.OrdinalIgnoreCase) ||
         deterministic.Result.Category.Equals("time", StringComparison.OrdinalIgnoreCase));

    if (positive)
    {
        counts["positives"]++;
        counts[kind == "current_date" ? "date_positives" : "time_positives"]++;
        selectedHashes.Add(Hash($"{id}\u001f{kind}\u001f{utterance}"));
        if (inlineCurrentDateTime)
        {
            counts["true_activations"]++;
        }
        else
        {
            counts["misses"]++;
            if (reveal)
                failureRows.Add(new { id, kind, utterance, annotated });
        }
    }
    else
    {
        counts["negatives"]++;
        if (inlineCurrentDateTime)
        {
            counts["false_activations"]++;
            if (reveal)
                failureRows.Add(new { id, kind, utterance, annotated, falseActivation = true });
        }
    }
}

selectedHashes.Sort(StringComparer.Ordinal);
var fingerprint = Hash(string.Join("\n", selectedHashes));
Console.WriteLine(JsonSerializer.Serialize(new
{
    dataset_sha256 = FileHash(datasetPath),
    partition,
    selection_fingerprint_sha256 = fingerprint,
    counts,
    failures = reveal ? failureRows : null
}, new JsonSerializerOptions { WriteIndented = true }));
return 0;

static string ClassifyTarget(string intent, string utterance, string annotated)
{
    if (!intent.Equals("datetime_query", StringComparison.Ordinal))
        return "other_intent";

    var lowerAnnotation = annotated.ToLowerInvariant();
    if (Regex.IsMatch(lowerAnnotation, @"\[date\s*:\s*today(?:'?s)?\]"))
        return "current_date";

    var lower = utterance.ToLowerInvariant();
    var explicitCurrentDate =
        !Regex.IsMatch(lower, @"\btell\s+me\s+a\s+date\b") &&
        Regex.IsMatch(
            lower,
            @"^(?:(?:hey|please)\s+|(?:can|could|would)\s+you\s+|do\s+you\s+know\s+)*(?:what(?:'s|\s+is)?\s+(?:the\s+)?(?:current\s+)?(?:date|day)|what\s+day\s+(?:is|it\s+is)|tell\s+me\s+(?:the\s+)?(?:current\s+)?date|please\s+tell\s+me\s+(?:the\s+)?date|current\s+(?:time\s+and\s+)?date)");
    if (explicitCurrentDate)
        return "current_date";

    var hasSemanticSlot = Regex.IsMatch(lowerAnnotation, @"\[(?:place_name|time_zone|date|event_name|time|timeofday)\s*:");
    if (!hasSemanticSlot && lower.Contains("time", StringComparison.Ordinal) &&
        !lower.Contains("date", StringComparison.Ordinal))
    {
        return "local_time";
    }

    return "datetime_other";
}

static string Hash(string value) => Convert.ToHexString(
    SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

static string FileHash(string path) => Convert.ToHexString(
    SHA256.HashData(File.ReadAllBytes(path))).ToLowerInvariant();
