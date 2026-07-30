########### Imports ##########

import argparse
import utils.utils_pprl as u

########### Main ##########

if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="Generate a random salt for hashing")
    parser.add_argument("--file", default=".env", help="Path to .env file (default: .env)")
    parser.add_argument("--length", type=int, default=32, help="Salt length in bytes (default: 32)")
    args = parser.parse_args()
    
    # Generate a .env file with a random salt for hashing
    u.generate_salt_file(file_path=args.file, length=args.length)
    print(f"Generated .env file with random SECRET_SALT for hashing at {args.file}.")