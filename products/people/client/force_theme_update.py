import os
import re

def replace_colors(directory):
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith(('.tsx', '.ts', '.css', '.html', '.js')):
                path = os.path.join(root, file)
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()

                new_content = content
                
                # Tailwind color utility replacements (bg, text, border, from, to, via, selection, accent, fill, stroke)
                prefixes = ['bg', 'text', 'border', 'from', 'to', 'via', 'selection', 'accent', 'fill', 'stroke', 'shadow', 'ring', 'outline']
                for prefix in prefixes:
                    # handle both normal and variant (hover:, focus:, dark:, etc.)
                    pattern = r'(\w+:)?' + prefix + r'-white(\/(\d+))?'
                    replacement = r'\1' + prefix + r'-[var(--bg-main)]\2'
                    
                    # Special case for text-white -> text-[var(--text-primary)]
                    if prefix == 'text':
                        replacement = r'\1' + prefix + r'-[var(--text-primary)]\2'
                    
                    new_content = re.sub(pattern, replacement, new_content)
                
                # replace hex codes shorthand and full
                # #ffffff, #fff, #f8fafc, #f1f5f9
                hex_replacements = {
                    r'#ffffff': 'var(--bg-main)',
                    r'#fff(?![0-9a-fA-F])': 'var(--bg-main)',
                    r'#f8fafc': 'var(--bg-main)',
                    r'#f1f5f9': 'var(--bg-main)',
                }
                for old, new in hex_replacements.items():
                    new_content = re.sub(old, new, new_content, flags=re.IGNORECASE)

                # Standalone CSS value "white" (e.g. background: white;)
                new_content = re.sub(r'(?<=[:\s])white(?=[;\s!}])', r'var(--bg-main)', new_content)

                if new_content != content:
                    print(f"Updating {path}")
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(new_content)

if __name__ == "__main__":
    replace_colors(r'c:\Users\DigiDARA\Documents\14 mar Digipeople\Digidarapeople\client\src')
