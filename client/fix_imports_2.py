import os

for root, _, files in os.walk('client/src'):
    for file in files:
        if file.endswith(('.tsx', '.ts')):
            path = os.path.join(root, file)
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()

            new_content = content.replace('from "./use-auth"', 'from "./use-auth-hook"')
            new_content = new_content.replace("from './use-auth'", "from './use-auth-hook'")
            
            # Since some files like App.tsx might have different relative paths
            new_content = new_content.replace('from "./hooks/use-auth"', 'from "./hooks/use-auth-hook"')

            if new_content != content:
                print(f"Updated {path}")
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(new_content)
