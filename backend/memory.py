import json
import os
import uuid
from typing import List, Dict, Any

MEMORY_FILE = "memory_store.json"

class EditorialMemory:
    def __init__(self, file_path=MEMORY_FILE, session_id=None):
        self.file_path = file_path
        self.session_id = session_id or str(uuid.uuid4())
        if not os.path.exists(self.file_path):
            self._save({})

    def _load(self) -> Dict[str, List[Dict[str, Any]]]:
        try:
            with open(self.file_path, "r") as f:
                data = json.load(f)
                if isinstance(data, list):
                    # Legacy schema detected (from before session-partitioning). Wipe it.
                    return {}
                return data
        except Exception:
            return {}

    def _save(self, data: Dict[str, List[Dict[str, Any]]]):
        with open(self.file_path, "w") as f:
            json.dump(data, f, indent=2)

    def save(self, key: str, data: dict):
        memory = self._load()
        if self.session_id not in memory:
            memory[self.session_id] = []
            
        session_memory = memory[self.session_id]
        
        # Prevent identical duplicate entries from spamming memory
        new_entry = {"key": key, "data": data}
        if new_entry not in session_memory:
            session_memory.append(new_entry)
            
        # Production safeguard: Bound the memory size to prevent OOM / infinite file growth
        if len(session_memory) > 50:
            memory[self.session_id] = session_memory[-50:]
            
        self._save(memory)

    def recall(self, query: str) -> List[Dict[str, Any]]:
        """Retrieve memories based on simple keyword overlap for the current session ONLY."""
        memory = self._load()
        session_memory = memory.get(self.session_id, [])
        
        query_words = set(query.lower().split())
        results = []
        for item in session_memory:
            key_words = set(item["key"].lower().split())
            overlap = len(query_words.intersection(key_words))
            if overlap > 0 or query.lower() in item["key"].lower():
                results.append(item)
                
        # If no specific semantic match, return up to 5 most recent memories for general context
        return results if results else session_memory[-5:]

    def clear(self):
        memory = self._load()
        if self.session_id in memory:
            del memory[self.session_id]
            self._save(memory)
