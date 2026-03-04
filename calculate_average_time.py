#!/usr/bin/env python3
import re

# Read the log file
with open('/home/smarthomevision/code/logs/ai.log', 'r') as f:
    content = f.read()

# Find all processing times using regex
pattern = r'Processing time: (\d+\.\d+)ms'
matches = re.findall(pattern, content)

# Convert to float and calculate statistics
times = [float(time) for time in matches]

if times:
    average = sum(times) / len(times)
    min_time = min(times)
    max_time = max(times)
    
    print(f"Processing Time Statistics")
    print(f"=" * 40)
    print(f"Total measurements: {len(times)}")
    print(f"Average time: {average:.2f}ms")
    print(f"Minimum time: {min_time:.2f}ms")
    print(f"Maximum time: {max_time:.2f}ms")
    print(f"=" * 40)
else:
    print("No processing time data found in logs")
