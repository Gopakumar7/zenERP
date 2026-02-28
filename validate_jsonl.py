import json
import os

def validate_jsonl(file_path):
    print(f"Validating {file_path}...")
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} not found.")
        return False
    
    valid_count = 0
    error_count = 0
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            try:
                data = json.loads(line)
                # Check for required fields for Phi-3 instruct format (using instruction/input/output convention or similar)
                if 'instruction' not in data or 'output' not in data:
                    print(f"Row {i}: Missing 'instruction' or 'output' field.")
                    error_count += 1
                else:
                    valid_count += 1
            except json.JSONDecodeError as e:
                print(f"Row {i}: Invalid JSON - {e}")
                error_count += 1
    
    print(f"Summary for {file_path}:")
    print(f"  Valid rows: {valid_count}")
    print(f"  Error rows: {error_count}")
    return error_count == 0

if __name__ == "__main__":
    files_to_validate = [
        "phi_erp_dataset.jsonl",
        "text_to_sql_examples.jsonl"
    ]
    
    all_valid = True
    for f in files_to_validate:
        if not validate_jsonl(f):
            all_valid = False
    
    if all_valid:
        print("\nAll datasets are valid and ready for training!")
    else:
        print("\nSome datasets have errors. Please fix them before training.")
