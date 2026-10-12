export function IconGlobe({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#4F46E5" />
      <circle cx="24" cy="24" r="16" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <ellipse cx="24" cy="24" rx="7.5" ry="16" stroke="#FFFFFF" strokeWidth="2.5" />
      <path d="M8.5 24h31" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <path d="M12 16h24" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeOpacity="0.9" />
      <path d="M12 32h24" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" strokeOpacity="0.9" />
    </svg>
  );
}

export function IconWhatsApp({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#25D366" />
      <path
        fill="#FFFFFF"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M24 9.5C16.007 9.5 9.5 16.007 9.5 24c0 2.812.805 5.438 2.215 7.643L10 38l6.55-1.718A14.364 14.364 0 0024 38.5c7.993 0 14.5-6.507 14.5-14.5S31.993 9.5 24 9.5zm0 26.544c-2.395 0-4.63-.733-6.48-1.986l-.464-.313-4.28 1.122 1.142-4.172-.303-.482A11.964 11.964 0 0112.04 24c0-6.606 5.374-11.98 11.98-11.98 6.606 0 11.98 5.374 11.98 11.98 0 6.606-5.374 11.98-11.98 11.98zm6.58-8.995c-.361-.18-2.135-1.054-2.466-1.174-.33-.12-.571-.18-.812.18-.24.361-.933 1.174-1.144 1.414-.21.241-.421.271-.782.09-.36-.18-1.523-.561-2.9-1.789-1.072-.956-1.796-2.138-2.007-2.499-.21-.361-.023-.556.158-.735.163-.162.361-.421.541-.632.18-.21.24-.361.361-.602.12-.24.06-.451-.03-.632-.09-.18-.812-1.956-1.113-2.678-.293-.703-.59-.607-.811-.618-.21-.011-.451-.013-.692-.013-.24 0-.632.09-.963.451-.33.361-1.263 1.234-1.263 3.011 0 1.777 1.293 3.493 1.474 3.734.18.241 2.545 3.886 6.166 5.447.862.372 1.534.594 2.057.76.864.275 1.651.236 2.274.143.694-.103 2.135-.873 2.436-1.716.3-.843.3-1.565.21-1.716-.09-.151-.33-.241-.691-.421z"
      />
    </svg>
  );
}

export function IconInstagram({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <radialGradient id="ig-corner-glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(7 41) rotate(-45) scale(40)">
          <stop offset="0%" stopColor="#FFDD55" />
          <stop offset="25%" stopColor="#FF543E" />
          <stop offset="65%" stopColor="#C837AB" />
        </radialGradient>
        <radialGradient id="ig-top-glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(41 7) rotate(135) scale(40)">
          <stop offset="0%" stopColor="#3771C8" />
          <stop offset="45%" stopColor="#6038B3" />
          <stop offset="100%" stopColor="#C837AB" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="48" height="48" rx="13" fill="url(#ig-corner-glow)" />
      <rect width="48" height="48" rx="13" fill="url(#ig-top-glow)" />
      <rect x="11.5" y="11.5" width="25" height="25" rx="7.5" stroke="#FFFFFF" strokeWidth="2.8" />
      <circle cx="24" cy="24" r="6.2" stroke="#FFFFFF" strokeWidth="2.8" />
      <circle cx="31.2" cy="16.8" r="1.6" fill="#FFFFFF" />
    </svg>
  );
}

export function IconMessenger({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="fb-msg-gradient" x1="0" y1="48" x2="48" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#006AFF" />
          <stop offset="45%" stopColor="#0084FF" />
          <stop offset="70%" stopColor="#A033FF" />
          <stop offset="100%" stopColor="#FF5280" />
        </linearGradient>
      </defs>
      <circle cx="24" cy="24" r="23" fill="url(#fb-msg-gradient)" />
      <path
        fill="#FFFFFF"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M24 10C15.992 10 9.5 15.938 9.5 23.26c0 4.172 2.11 7.9 5.427 10.254V38l4.985-2.736c1.294.359 2.666.552 4.088.552 8.008 0 14.5-5.938 14.5-13.26S32.008 10 24 10zm1.412 17.854l-3.655-3.9-7.135 3.9 7.85-8.337 3.745 3.9 7.045-3.9-7.85 8.337z"
      />
    </svg>
  );
}

export function IconFacebook({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="24" cy="24" r="23" fill="#1877F2" />
      <path
        fill="#FFFFFF"
        d="M30 25.5l.8-5.5h-5.3v-3.6c0-1.5.7-3 3.1-3H31V8.2c-.5-.1-1.8-.2-3.1-.2-5.7 0-9.4 3.5-9.4 9.7V20H13v5.5h5.5V41h6.6V25.5H30z"
      />
    </svg>
  );
}

export function ChannelIcon({ channel, className = "h-4 w-4" }: { channel: string; className?: string }) {
  switch (channel.toLowerCase()) {
    case "whatsapp":
      return <IconWhatsApp className={className} />;
    case "instagram":
      return <IconInstagram className={className} />;
    case "messenger":
      return <IconMessenger className={className} />;
    case "facebook":
      return <IconFacebook className={className} />;
    default:
      return <IconGlobe className={className} />;
  }
}

