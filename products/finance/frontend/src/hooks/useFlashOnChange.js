import { useEffect, useRef, useState } from "react";

export default function useFlashOnChange(value) {
  const previous = useRef(value);
  const [flashing, setFlashing] = useState(false);

  useEffect(() => {
    if (previous.current === value) return;
    previous.current = value;
    setFlashing(true);
    const timer = window.setTimeout(() => setFlashing(false), 400);
    return () => window.clearTimeout(timer);
  }, [value]);

  return flashing ? "flash-on-change" : "";
}
