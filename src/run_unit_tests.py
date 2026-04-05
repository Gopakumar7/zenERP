import subprocess
import os
import sys

def run_unit_tests():
    print("========================================")
    print("   MindZen ERP - Master Unit Tests      ")
    print("========================================")
    
    # Check if we are in 'src' or root
    cwd = os.getcwd()
    if os.path.basename(cwd) != 'src':
        src_path = os.path.join(cwd, 'src')
    else:
        src_path = cwd
        
    print(f"Working Directory: {src_path}")
    
    # 1. Django Standard Tests
    print("\n[STEP 1] Running Django Unit Tests (Model Integrity)")
    cmd = [sys.executable, "manage.py", "test", "tests"]
    result = subprocess.run(cmd, cwd=src_path)
    
    if result.returncode != 0:
        print("\n[ERROR] Django Unit Tests failed.")
        return False
        
    # 2. Add other specific logic tests if they are standalone
    standalone_tests = ["test_tax_calc.py", "test_tax_calc_complex.py", "test_api_price.py"]
    for test in standalone_tests:
        test_file = os.path.join(src_path, test)
        if os.path.exists(test_file):
            print(f"\n[STEP] Running {test}...")
            res = subprocess.run([sys.executable, test], cwd=src_path)
            if res.returncode != 0:
                print(f"[ERROR] {test} failed.")
                return False
                
    print("\n========================================")
    print("   [SUCCESS] ALL Unit Tests Passed!     ")
    print("========================================")
    return True

if __name__ == "__main__":
    if not run_unit_tests():
        sys.exit(1)
    sys.exit(0)
