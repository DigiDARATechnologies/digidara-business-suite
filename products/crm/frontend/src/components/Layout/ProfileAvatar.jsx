import { IconCrown } from "@tabler/icons-react";
import { useState } from "react";

function initialsFor(user) {
  const saved = String(user?.avatar_initials || "").trim();
  if (saved) return saved.slice(0, 2).toUpperCase();
  const words = String(user?.name || "User").trim().split(/\s+/).filter(Boolean);
  return words.slice(0, 2).map((word) => word[0]).join("").toUpperCase() || "U";
}

export default function ProfileAvatar({ user, className = "" }) {
  const initials = initialsFor(user);
  const savedColor = String(user?.avatar_color || "").trim();
  const accent = /^#[0-9a-f]{6}$/i.test(savedColor) ? savedColor : "#5b45c6";
  const isAdmin = user?.role === "admin" || user?.permission_role === "admin";
  const photo = String(user?.avatar_url || "").trim();
  const [failedPhoto, setFailedPhoto] = useState("");
  const visiblePhoto = photo && failedPhoto !== photo ? photo : "";

  return (
    <div
      className={`avatar profile-avatar ${isAdmin ? "admin" : ""} ${visiblePhoto ? "has-photo" : ""} ${className}`.trim()}
      style={{ "--avatar-accent": accent }}
      role="img"
      aria-label={`${user?.name || "User"} profile`}
      title={user?.name || "User profile"}
    >
      {visiblePhoto ? <img src={visiblePhoto} alt="" referrerPolicy="no-referrer" onError={() => setFailedPhoto(photo)} /> : <>{isAdmin && <IconCrown className="profile-avatar-crown" size={13} stroke={2.4} aria-hidden="true" />}<span>{initials}</span></>}
      <i className="profile-avatar-status" aria-hidden="true" />
    </div>
  );
}
