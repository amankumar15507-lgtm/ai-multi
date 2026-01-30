# Find unpaired triple quotes
with open('agentic/crewai_system.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

in_string = False
line_num = 0
for i, line in enumerate(lines, 1):
    count = line.count('"""')
    if count > 0:
        print(f"Line {i}: {count} triple quotes - {line.rstrip()[:80]}")
        for _ in range(count):
            in_string = not in_string
        if in_string:
            print(f"  -> String OPENED")
        else:
            print(f"  -> String CLOSED")

if in_string:
    print("\nERROR: Unterminated string at end of file!")
else:
    print("\nOK: All strings balanced")
