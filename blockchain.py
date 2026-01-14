import hashlib
import json
from time import time
import pickle # NEW IMPORT
import os # NEW IMPORT

# Define the file path for persistent storage
BLOCKCHAIN_FILE = 'certichain.dat'

class Blockchain(object):
    def __init__(self):
        # Check if a saved chain exists, otherwise create new
        if os.path.exists(BLOCKCHAIN_FILE):
            self.chain, self.current_certificates = self.load_chain()
        else:
            self.chain = []
            self.current_certificates = []
            # Create the genesis block if loading failed or file didn't exist
            self.new_block(proof=100, previous_hash='1')
            self.save_chain() # Save Genesis Block immediately

    def new_block(self, proof, previous_hash=None):
        """Creates a new Block and adds it to the chain."""
        block = {
            'index': len(self.chain) + 1,
            'timestamp': time(),
            'certificates': self.current_certificates, 
            'proof': proof,
            'previous_hash': previous_hash or self.hash(self.chain[-1]) if self.chain else '1',
        }
        self.current_certificates = []
        self.chain.append(block)
        
        # CRITICAL: Save the updated chain to disk after every new block
        self.save_chain()
        
        return block

    # ... (new_certificate, last_block, hash, proof_of_work, valid_proof functions remain the same) ...
    def new_certificate(self, certificate_hash: str, recipient_id: str, issuer_id: str):
        """Adds a new certificate transaction (the file hash) to the list."""
        self.current_certificates.append({
            'hash': certificate_hash,
            'recipient': recipient_id,
            'issuer': issuer_id,
            'timestamp': time(),
        })
        return self.last_block['index'] + 1

    @property
    def last_block(self):
        return self.chain[-1]

    @staticmethod
    def hash(block):
        """Creates a SHA-256 hash of a Block."""
        block_string = json.dumps(block, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def proof_of_work(self, last_proof):
        """Finds a number 'proof' such that hash(proof, last_proof) contains 4 leading zeros."""
        proof = 0
        while self.valid_proof(last_proof, proof) is False:
            proof += 1
        return proof

    @staticmethod
    def valid_proof(last_proof, proof):
        """Validates the Proof."""
        guess = f'{last_proof}{proof}'.encode()
        guess_hash = hashlib.sha256(guess).hexdigest()
        return guess_hash[:4] == "0000"
    
    # --- NEW PERSISTENCE METHODS ---
    def save_chain(self):
        """Saves the blockchain state (chain and transactions) to disk."""
        with open(BLOCKCHAIN_FILE, 'wb') as f:
            pickle.dump((self.chain, self.current_certificates), f)

    def load_chain(self):
        """Loads the blockchain state from disk."""
        print("LOADING: Restoring blockchain state from disk...")
        try:
            with open(BLOCKCHAIN_FILE, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            print(f"ERROR LOADING CHAIN: {e}. Starting new chain.")
            return [], [] # Return empty lists on error
