"""
Session Policy Constants and Management
Stabilized session policy configuration with validation and migration support
"""

import logging
from datetime import timedelta
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)


class SessionPolicy:
    """Session policy configuration with validation"""
    
    # Valid session policy versions
    POLICY_VERSIONS = {
        "idle-30-v1": {
            "description": "Idle timeout 30 minutes - Version 1",
            "access_token_minutes": 15,
            "refresh_token_minutes": 30,
            "idle_timeout_minutes": 30,
            "max_session_hours": 8,
            "requires_refresh": False,
        },
        "idle-60-v1": {
            "description": "Idle timeout 60 minutes - Version 1",
            "access_token_minutes": 15,
            "refresh_token_minutes": 60,
            "idle_timeout_minutes": 60,
            "max_session_hours": 12,
            "requires_refresh": False,
        },
        "idle-30-v2": {
            "description": "Idle timeout 30 minutes - Version 2 (Enhanced security)",
            "access_token_minutes": 15,
            "refresh_token_minutes": 30,
            "idle_timeout_minutes": 30,
            "max_session_hours": 8,
            "requires_refresh": True,  # Requires manual refresh
        },
        "strict-15-v1": {
            "description": "Strict 15-minute timeout - Version 1",
            "access_token_minutes": 10,
            "refresh_token_minutes": 15,
            "idle_timeout_minutes": 15,
            "max_session_hours": 4,
            "requires_refresh": True,
        },
    }
    
    # Default policy
    DEFAULT_POLICY = "idle-30-v1"
    
    # Legacy policy support (for migration)
    LEGACY_POLICIES = ["legacy-v1", "none"]
    
    @classmethod
    def validate_policy(cls, policy: str) -> Tuple[bool, Optional[str]]:
        """
        Validate session policy version
        Returns (is_valid, error_message)
        """
        if not policy:
            return False, "Session policy cannot be empty"
        
        if policy in cls.POLICY_VERSIONS:
            return True, None
        
        if policy in cls.LEGACY_POLICIES:
            logger.warning(f"Using legacy session policy: {policy}")
            return True, None
        
        return False, f"Invalid session policy: {policy}. Valid policies: {list(cls.POLICY_VERSIONS.keys())}"
    
    @classmethod
    def get_policy_config(cls, policy: str) -> Dict:
        """Get configuration for a specific policy"""
        is_valid, error = cls.validate_policy(policy)
        if not is_valid:
            logger.error(f"Invalid policy requested: {error}")
            return cls.POLICY_VERSIONS[cls.DEFAULT_POLICY]
        
        return cls.POLICY_VERSIONS.get(policy, cls.POLICY_VERSIONS[cls.DEFAULT_POLICY])
    
    @classmethod
    def get_token_expiry(cls, policy: str) -> Tuple[timedelta, timedelta]:
        """
        Get access and refresh token expiry for a policy
        Returns (access_token_expires, refresh_token_expires)
        """
        config = cls.get_policy_config(policy)
        access_expires = timedelta(minutes=config["access_token_minutes"])
        refresh_expires = timedelta(minutes=config["refresh_token_minutes"])
        return access_expires, refresh_expires
    
    @classmethod
    def get_idle_timeout(cls, policy: str) -> int:
        """Get idle timeout in minutes for a policy"""
        config = cls.get_policy_config(policy)
        return config["idle_timeout_minutes"]
    
    @classmethod
    def get_max_session_duration(cls, policy: str) -> int:
        """Get maximum session duration in hours for a policy"""
        config = cls.get_policy_config(policy)
        return config["max_session_hours"]
    
    @classmethod
    def requires_manual_refresh(cls, policy: str) -> bool:
        """Check if policy requires manual refresh"""
        config = cls.get_policy_config(policy)
        return config["requires_refresh"]
    
    @classmethod
    def is_policy_upgrade(cls, old_policy: str, new_policy: str) -> bool:
        """
        Check if new policy is an upgrade from old policy
        Used to determine if sessions should be invalidated
        """
        old_config = cls.get_policy_config(old_policy)
        new_config = cls.get_policy_config(new_policy)
        
        # Policy is considered an upgrade if:
        # - It has stricter timeout settings
        # - It requires manual refresh
        # - It has shorter max session duration
        
        if new_config["requires_refresh"] and not old_config["requires_refresh"]:
            return True
        
        if new_config["idle_timeout_minutes"] < old_config["idle_timeout_minutes"]:
            return True
        
        if new_config["max_session_hours"] < old_config["max_session_hours"]:
            return True
        
        return False
    
    @classmethod
    def get_policy_upgrade_message(cls, old_policy: str, new_policy: str) -> str:
        """Get user-friendly message for policy upgrade"""
        if old_policy == new_policy:
            return ""
        
        if cls.is_policy_upgrade(old_policy, new_policy):
            old_config = cls.get_policy_config(old_policy)
            new_config = cls.get_policy_config(new_policy)
            
            changes = []
            if new_config["idle_timeout_minutes"] < old_config["idle_timeout_minutes"]:
                changes.append(f"idle timeout reduced from {old_config['idle_timeout_minutes']} to {new_config['idle_timeout_minutes']} minutes")
            if new_config["max_session_hours"] < old_config["max_session_hours"]:
                changes.append(f"max session duration reduced from {old_config['max_session_hours']} to {new_config['max_session_hours']} hours")
            if new_config["requires_refresh"] and not old_config["requires_refresh"]:
                changes.append("manual refresh now required")
            
            if changes:
                return f"Security policy updated: {', '.join(changes)}. Please sign in again."
        
        return "Security policy has been updated. Please sign in again."
    
    @classmethod
    def get_all_policies(cls) -> Dict[str, Dict]:
        """Get all available policies with their configurations"""
        return cls.POLICY_VERSIONS.copy()
    
    @classmethod
    def add_custom_policy(cls, policy_name: str, config: Dict) -> Tuple[bool, Optional[str]]:
        """
        Add a custom session policy
        Returns (success, error_message)
        """
        required_keys = {
            "description", "access_token_minutes", "refresh_token_minutes",
            "idle_timeout_minutes", "max_session_hours", "requires_refresh"
        }
        
        if not all(key in config for key in required_keys):
            return False, f"Missing required keys: {required_keys - set(config.keys())}"
        
        # Validate values
        try:
            if config["access_token_minutes"] <= 0:
                return False, "access_token_minutes must be positive"
            if config["refresh_token_minutes"] <= 0:
                return False, "refresh_token_minutes must be positive"
            if config["idle_timeout_minutes"] <= 0:
                return False, "idle_timeout_minutes must be positive"
            if config["max_session_hours"] <= 0:
                return False, "max_session_hours must be positive"
            if config["refresh_token_minutes"] < config["access_token_minutes"]:
                return False, "refresh_token_minutes must be >= access_token_minutes"
        except (TypeError, ValueError) as e:
            return False, f"Invalid configuration values: {e}"
        
        cls.POLICY_VERSIONS[policy_name] = config
        logger.info(f"Added custom session policy: {policy_name}")
        return True, None


class SessionPolicyManager:
    """Session policy manager for runtime policy management"""
    
    def __init__(self):
        self._current_policy = None
        self._policy_history = []
    
    def set_current_policy(self, policy: str):
        """Set the current session policy"""
        is_valid, error = SessionPolicy.validate_policy(policy)
        if not is_valid:
            logger.error(f"Failed to set session policy: {error}")
            raise ValueError(error)
        
        old_policy = self._current_policy
        self._current_policy = policy
        
        if old_policy and old_policy != policy:
            self._policy_history.append({
                "old_policy": old_policy,
                "new_policy": policy,
                "timestamp": datetime.utcnow().isoformat(),
                "is_upgrade": SessionPolicy.is_policy_upgrade(old_policy, policy)
            })
            logger.info(f"Session policy changed from {old_policy} to {policy}")
    
    def get_current_policy(self) -> str:
        """Get the current session policy"""
        return self._current_policy or SessionPolicy.DEFAULT_POLICY
    
    def get_policy_history(self) -> list:
        """Get policy change history"""
        return self._policy_history.copy()
    
    def should_invalidate_sessions(self, new_policy: str) -> bool:
        """Check if sessions should be invalidated for a policy change"""
        if not self._current_policy:
            return False
        
        return SessionPolicy.is_policy_upgrade(self._current_policy, new_policy)
    
    def get_invalidation_message(self, new_policy: str) -> str:
        """Get user message for session invalidation"""
        if not self._current_policy:
            return "Security policy has been updated. Please sign in again."
        
        return SessionPolicy.get_policy_upgrade_message(self._current_policy, new_policy)


# Global session policy manager instance
session_policy_manager = SessionPolicyManager()


def validate_session_policy_config(policy: str) -> Tuple[bool, Optional[str]]:
    """
    Validate session policy configuration
    Returns (is_valid, error_message)
    """
    return SessionPolicy.validate_policy(policy)


def get_session_policy_config(policy: str) -> Dict:
    """Get session policy configuration"""
    return SessionPolicy.get_policy_config(policy)


def check_policy_migration(old_policy: str, new_policy: str) -> Tuple[bool, str]:
    """
    Check if policy change requires session invalidation
    Returns (should_invalidate, user_message)
    """
    should_invalidate = SessionPolicy.is_policy_upgrade(old_policy, new_policy)
    message = SessionPolicy.get_policy_upgrade_message(old_policy, new_policy)
    return should_invalidate, message