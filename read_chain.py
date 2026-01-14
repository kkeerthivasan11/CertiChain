import pickle
import os
import json # To pretty-print the output

BLOCKCHAIN_FILE = 'certichain.dat'

def load_and_print_chain():
    """Loads the blockchain state from disk and prints it."""
    
    if not os.path.exists(BLOCKCHAIN_FILE):
        print(f"Error: Blockchain file '{BLOCKCHAIN_FILE}' not found.")
        return

    print(f"Attempting to load blockchain data from: {BLOCKCHAIN_FILE}")
    
    try:
        with open(BLOCKCHAIN_FILE, 'rb') as f:
            # Pickle stores the data as a tuple: (chain_list, current_transactions_list)
            chain_data, current_transactions = pickle.load(f)
            
            print("\n" + "="*50)
            print(" Successfully Loaded Blockchain Data")
            print("="*50 + "\n")
            
            print("--- Full Chain ---")
            # Use json.dumps for nice formatting of the list of dictionaries
            print(json.dumps(chain_data, indent=4, sort_keys=True))
            
            print("\n--- Current Pending Transactions (if any) ---")
            print(json.dumps(current_transactions, indent=4, sort_keys=True))
            
            print("\n" + "="*50)
            print(f" Total Blocks in Chain: {len(chain_data)}")
            print("="*50)

    except Exception as e:
        print(f"\nError loading or reading the blockchain file: {e}")
        print("The file might be corrupted or was saved incorrectly.")

if __name__ == "__main__":
    load_and_print_chain()

    

