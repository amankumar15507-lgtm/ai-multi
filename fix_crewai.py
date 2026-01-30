# -*- coding: utf-8 -*-
"""Fix ALL corrupted crewai_system.py file"""

# Read the file
with open('agentic/crewai_system.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix each line
fixed_lines = []
for line in lines:
    # Replace all occurrences of safe_safe_safe... with safe_print
    # Also remove the [TIMEOUT][SUCCESS][THREAD][SYNC][ERROR][WARN][OK] pattern
    if 'safe_safe_safe_safe_safe_safe_safe_print(f"[TIMEOUT][SUCCESS][THREAD][SYNC][ERROR][WARN][OK]' in line:
        # Extract the part after the tags
        parts = line.split('[TIMEOUT][SUCCESS][THREAD][SYNC][ERROR][WARN][OK]')
        if len(parts) ==2:
            indent = line[:line.index('safe_safe')]
            rest_of_line = parts[1]
            # Remove any leading emoji/whitespace and reconstruct
            # The message starts after one or more Unicode characters
            import re
            # Find where the actual message starts (after emojis/special chars)
            match = re.search(r'[a-zA-Z\[]', rest_of_line)
            if match:
                message_part = rest_of_line[match.start():]
                fixed_line = f'{indent}safe_print(f"{message_part}'
            else:
                fixed_line = f'{indent}safe_print(f"{rest_of_line}'
            fixed_lines.append(fixed_line)
        else:
            fixed_lines.append(line)
    else:
        fixed_lines.append(line)

# Write back
with open('agentic/crewai_system.py', 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)

print("Fixed ALL corrupted lines!")
