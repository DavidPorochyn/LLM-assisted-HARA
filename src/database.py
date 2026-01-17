import redis
import uuid
import json

class SafetyDataManager:
    def __init__(self, redis_client: redis.Redis):
        self.r = redis_client

    def _get_deterministic_id(self, content: str) -> str:
        # Use a project-specific namespace (salt)
        namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8') 
        return str(uuid.uuid5(namespace, content))