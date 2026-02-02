import argparse
import re
import json
import sys
import statistics
from typing import Dict, List, NamedTuple, Optional
from collections import Counter

LOG_PATTERN = re.compile(
    r".+(?:method=(?P<method>\w+))\s+(?:path=(?P<path>[^\s]+))\s+(?:status=(?P<status>\d{3}))\s+(?:latency_ms=(?P<latency_ms>\d+))"
)


THRESHOLD_ERROR_5XX_PERCENT = 2.0
THRESHOLD_P95_LATENCY_MS = 800

class LogEntry(NamedTuple):
    """Immutable representation of a parsed log entry."""
    method: str
    path: str
    status: int
    latency_ms: int

def parse_log_line(line: str) -> Optional[LogEntry]:
    """
    Parses a single log line using regex.
    Returns None if the line format is invalid, allowing the processor to skip malformed lines.
    """
    match = LOG_PATTERN.search(line)
    if not match:
        return None
    
    data = match.groupdict()
    try:
        return LogEntry(
            method=data['method'],
            path=data['path'],
            status=int(data['status']),
            latency_ms=int(data['latency_ms'])
        )
    except (ValueError, KeyError):
        return None

def calculate_percentile(data: List[int], percentile: float) -> int:
    """Calculates the n-th percentile from a list of integers."""
    if not data:
        return 0

    return int(statistics.quantiles(data, n=100, method='inclusive')[int(percentile*100)-1])

def analyze_logs(file_path: str):
    """
    Main analysis logic.
    Reads file line by line (memory efficient) and aggregates stats.
    """
    total_requests = 0
    errors_4or5xx = 0
    errors_5xx = 0
    latencies: List[int] = []
    path_errors: Counter = Counter()

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                
                entry = parse_log_line(line)
                if not entry:
                    continue

                total_requests += 1
                latencies.append(entry.latency_ms)


                if 400 <= entry.status < 600:
                    errors_4or5xx += 1
                    path_errors[entry.path] += 1
                
                if 500 <= entry.status < 600:
                    errors_5xx += 1

    except FileNotFoundError:
        print(f"Error: File '{file_path}' not found.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error reading file: {e}", file=sys.stderr)
        sys.exit(1)

    if total_requests == 0:
        print(json.dumps({"message": "No valid log entries found."}, indent=2))
        return


    percent_errors_total = (errors_4or5xx / total_requests) * 100
    percent_errors_5xx = (errors_5xx / total_requests) * 100
    

    p95_latency = calculate_percentile(latencies, 0.95)
    p99_latency = calculate_percentile(latencies, 0.99)


    top_bad_endpoints = [
        {"path": path, "count": count} 
        for path, count in path_errors.most_common(5)
    ]


    alert_triggered = False
    alert_messages = []
    
    if percent_errors_5xx > THRESHOLD_ERROR_5XX_PERCENT:
        alert_triggered = True
        alert_messages.append(f"High 5xx Error Rate detected: {percent_errors_5xx:.2f}% > {THRESHOLD_ERROR_5XX_PERCENT}%")
        
    if p95_latency > THRESHOLD_P95_LATENCY_MS:
        alert_triggered = True
        alert_messages.append(f"High P95 Latency detected: {p95_latency}ms > {THRESHOLD_P95_LATENCY_MS}ms")


    output = {
        "analysis": {
            "total_requests": total_requests,
            "error_rate_percent": round(percent_errors_total, 2),
            "error_rate_5xx_percent": round(percent_errors_5xx, 2),
            "latency_p95": p95_latency,
            "latency_p99": p99_latency,
            "top_error_endpoints": top_bad_endpoints
        },
        "alert": {
            "triggered": alert_triggered,
            "messages": alert_messages
        }
    }

    print(json.dumps(output, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze web server logs for performance metrics.")
    parser.add_argument("file", help="Path to the log file")
    args = parser.parse_args()

    analyze_logs(args.file)
