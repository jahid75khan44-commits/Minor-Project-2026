import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, desc, delete
from sqlalchemy.orm import Session
from app.db.base import SessionLocal
from app.db.models import (
    User,
    UserPreference,
    SavedLocationModel,
    Conversation,
    Message,
    NotificationModel,
    WeatherCache,
)


class PersistenceRepository:
    @staticmethod
    def ensure_user(db: Session, user_id: str) -> User:
        uid = (user_id or "guest").strip()[:64] or "guest"
        user = db.get(User, uid)
        if not user:
            user = User(id=uid, username=f"User {uid[:12]}" if uid != "guest" else "Guest User")
            db.add(user)
            db.flush()
        return user

    # ─── Weather Cache ────────────────────────────────────────────────────────
    @staticmethod
    def get_cache(cache_key: str) -> Optional[Dict[str, Any]]:
        with SessionLocal() as db:
            row = db.get(WeatherCache, cache_key)
            if not row:
                return None
            exp = row.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                db.delete(row)
                db.commit()
                return None
            try:
                return json.loads(row.payload_json)
            except Exception:
                return None

    @staticmethod
    def set_cache(cache_key: str, provider: str, payload: Dict[str, Any], ttl_seconds: int = 600) -> None:
        with SessionLocal() as db:
            now = datetime.now(timezone.utc)
            expires = now + timedelta(seconds=ttl_seconds)
            existing = db.get(WeatherCache, cache_key)
            serialized = json.dumps(payload)
            if existing:
                existing.payload_json = serialized
                existing.provider = provider
                existing.expires_at = expires
            else:
                db.add(
                    WeatherCache(
                        cache_key=cache_key,
                        provider=provider,
                        payload_json=serialized,
                        expires_at=expires,
                        created_at=now,
                    )
                )
            db.commit()

    # ─── Conversations & Messages (Multi-Turn Memory Isolation) ───────────────
    @staticmethod
    def get_or_create_conversation(
        user_id: str, session_id: Optional[str] = None, language: str = "en"
    ) -> Conversation:
        with SessionLocal() as db:
            PersistenceRepository.ensure_user(db, user_id)
            sid = (session_id or "").strip() or f"sess_{uuid.uuid4().hex[:12]}"
            conv = db.get(Conversation, sid)
            if conv:
                if conv.user_id != user_id:
                    # Never leak or mix another user's session! Create isolated session
                    sid = f"sess_{uuid.uuid4().hex[:12]}"
                    conv = None
            if not conv:
                conv = Conversation(id=sid, user_id=user_id, language=language)
                db.add(conv)
                db.commit()
                db.refresh(conv)
            return conv

    @staticmethod
    def update_conversation_location(
        session_id: str,
        user_id: str,
        location_name: str,
        lat: float,
        lon: float,
        pincode: Optional[str] = None,
        title: Optional[str] = None,
    ) -> None:
        with SessionLocal() as db:
            conv = db.get(Conversation, session_id)
            if not conv or conv.user_id != user_id:
                return
            conv.active_location = location_name
            conv.active_lat = lat
            conv.active_lon = lon
            conv.active_pincode = pincode
            if title and conv.title == "Weather Conversation":
                conv.title = title[:180]
            conv.updated_at = datetime.now(timezone.utc)
            db.commit()

    @staticmethod
    def append_message(
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        intent: Optional[str] = None,
        detected_language: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        with SessionLocal() as db:
            conv = db.get(Conversation, session_id)
            if not conv or conv.user_id != user_id:
                return
            msg = Message(
                conversation_id=session_id,
                user_id=user_id,
                role=role,
                content=content,
                intent=intent,
                detected_language=detected_language,
                metadata_json=json.dumps(metadata or {}),
            )
            conv.updated_at = datetime.now(timezone.utc)
            db.add(msg)
            db.commit()

    @staticmethod
    def get_recent_messages(session_id: str, user_id: str, limit: int = 12) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            conv = db.get(Conversation, session_id)
            if not conv or conv.user_id != user_id:
                return []
            stmt = (
                select(Message)
                .where(Message.conversation_id == session_id, Message.user_id == user_id)
                .order_by(desc(Message.id))
                .limit(limit)
            )
            rows = list(reversed(db.scalars(stmt).all()))
            return [
                {
                    "id": r.id,
                    "role": r.role,
                    "content": r.content,
                    "intent": r.intent,
                    "detected_language": r.detected_language,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    @staticmethod
    def list_conversations(user_id: str, limit: int = 25) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            stmt = (
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(desc(Conversation.updated_at))
                .limit(limit)
            )
            rows = db.scalars(stmt).all()
            return [
                {
                    "session_id": c.id,
                    "title": c.title,
                    "active_location": c.active_location,
                    "active_pincode": c.active_pincode,
                    "language": c.language,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None,
                }
                for c in rows
            ]

    @staticmethod
    def delete_conversation(session_id: str, user_id: str) -> bool:
        with SessionLocal() as db:
            conv = db.get(Conversation, session_id)
            if not conv or conv.user_id != user_id:
                return False
            db.delete(conv)
            db.commit()
            return True

    @staticmethod
    def delete_all_conversations(user_id: str) -> int:
        with SessionLocal() as db:
            conversations = db.scalars(
                select(Conversation).where(Conversation.user_id == user_id)
            ).all()
            count = len(conversations)
            for conversation in conversations:
                db.delete(conversation)
            db.commit()
            return count

    # ─── Preferences & Saved Locations ────────────────────────────────────────
    @staticmethod
    def get_preferences(user_id: str) -> Dict[str, Any]:
        with SessionLocal() as db:
            PersistenceRepository.ensure_user(db, user_id)
            pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
            if not pref:
                pref = UserPreference(user_id=user_id)
                db.add(pref)
                db.commit()
                db.refresh(pref)
            return {
                "user_id": user_id,
                "temperature_unit": pref.temperature_unit,
                "language": pref.language,
                "occupation": pref.occupation,
                "theme": pref.theme,
                "voice_speed": pref.voice_speed,
                "notifications_enabled": pref.notifications_enabled,
                "notification_categories": json.loads(pref.notification_categories_json or "{}"),
                "recent_searches": json.loads(pref.recent_searches_json or "[]"),
            }

    @staticmethod
    def update_preferences(user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with SessionLocal() as db:
            PersistenceRepository.ensure_user(db, user_id)
            pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
            if not pref:
                pref = UserPreference(user_id=user_id)
                db.add(pref)
            for field in ("temperature_unit", "language", "occupation", "theme", "voice_speed", "notifications_enabled"):
                if field in updates and updates[field] is not None:
                    setattr(pref, field, updates[field])
            if "notification_categories" in updates and updates["notification_categories"] is not None:
                pref.notification_categories_json = json.dumps(updates["notification_categories"])
            if "recent_searches" in updates and updates["recent_searches"] is not None:
                pref.recent_searches_json = json.dumps(updates["recent_searches"][:15])
            db.commit()
        return PersistenceRepository.get_preferences(user_id)

    @staticmethod
    def list_saved_locations(user_id: str) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(select(SavedLocationModel).where(SavedLocationModel.user_id == user_id)).all()
            return [
                {
                    "id": r.id,
                    "label": r.label,
                    "name": r.name,
                    "pincode": r.pincode,
                    "district": r.district,
                    "state": r.state,
                    "latitude": r.latitude,
                    "longitude": r.longitude,
                }
                for r in rows
            ]

    @staticmethod
    def add_saved_location(user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        with SessionLocal() as db:
            PersistenceRepository.ensure_user(db, user_id)
            loc_id = payload.get("id") or f"loc_{uuid.uuid4().hex[:10]}"
            item = SavedLocationModel(
                id=loc_id,
                user_id=user_id,
                label=payload.get("label", "Custom"),
                name=payload["name"],
                pincode=payload.get("pincode"),
                district=payload.get("district"),
                state=payload.get("state"),
                latitude=float(payload["latitude"]),
                longitude=float(payload["longitude"]),
            )
            db.add(item)
            db.commit()
            return {
                "id": item.id,
                "label": item.label,
                "name": item.name,
                "pincode": item.pincode,
                "district": item.district,
                "state": item.state,
                "latitude": item.latitude,
                "longitude": item.longitude,
            }

    @staticmethod
    def delete_saved_location(user_id: str, loc_id: str) -> bool:
        with SessionLocal() as db:
            item = db.get(SavedLocationModel, loc_id)
            if not item or item.user_id != user_id:
                return False
            db.delete(item)
            db.commit()
            return True

    # ─── Notifications with Duplicate Prevention ──────────────────────────────
    @staticmethod
    def create_notification_if_new(
        user_id: str,
        location_name: str,
        category: str,
        severity: str,
        title: str,
        message: str,
        is_official: bool,
        source: str,
        dedup_hours: int = 6,
    ) -> Optional[Dict[str, Any]]:
        raw = f"{user_id}|{location_name}|{category}|{severity}|{title}".lower()
        dedup_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
        cutoff = datetime.now(timezone.utc) - timedelta(hours=dedup_hours)

        with SessionLocal() as db:
            PersistenceRepository.ensure_user(db, user_id)
            existing = db.scalar(
                select(NotificationModel).where(
                    NotificationModel.user_id == user_id,
                    NotificationModel.dedup_hash == dedup_hash,
                    NotificationModel.created_at >= cutoff,
                )
            )
            if existing:
                return None

            notif = NotificationModel(
                id=f"ntf_{uuid.uuid4().hex[:12]}",
                user_id=user_id,
                location_name=location_name,
                category=category,
                severity=severity,
                title=title,
                message=message,
                dedup_hash=dedup_hash,
                is_official=is_official,
                is_read=False,
                source=source,
            )
            db.add(notif)
            db.commit()
            db.refresh(notif)
            return {
                "id": notif.id,
                "location_name": notif.location_name,
                "category": notif.category,
                "severity": notif.severity,
                "title": notif.title,
                "message": notif.message,
                "is_official": notif.is_official,
                "is_read": notif.is_read,
                "source": notif.source,
                "created_at": notif.created_at.isoformat() if notif.created_at else None,
            }

    @staticmethod
    def list_notifications(user_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        with SessionLocal() as db:
            stmt = (
                select(NotificationModel)
                .where(NotificationModel.user_id == user_id)
                .order_by(desc(NotificationModel.created_at))
                .limit(limit)
            )
            rows = db.scalars(stmt).all()
            return [
                {
                    "id": r.id,
                    "location_name": r.location_name,
                    "category": r.category,
                    "severity": r.severity,
                    "title": r.title,
                    "message": r.message,
                    "is_official": r.is_official,
                    "is_read": r.is_read,
                    "source": r.source,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    @staticmethod
    def mark_notification_read(user_id: str, notif_id: str) -> bool:
        with SessionLocal() as db:
            item = db.get(NotificationModel, notif_id)
            if not item or item.user_id != user_id:
                return False
            item.is_read = True
            db.commit()
            return True

    @staticmethod
    def clear_notifications(user_id: str) -> int:
        with SessionLocal() as db:
            res = db.execute(delete(NotificationModel).where(NotificationModel.user_id == user_id))
            db.commit()
            return res.rowcount or 0


repo = PersistenceRepository()
