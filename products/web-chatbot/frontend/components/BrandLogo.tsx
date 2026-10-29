/** The BizDARA wordmark. Both files have a transparent background; pass `onDark` for surfaces that are always
 *  dark (the dashboard sidebar), which use the lighter-blue file so the lettering stays readable. */
export function BrandLogo({ className = "h-10", onDark = false }: { className?: string; onDark?: boolean }) {
  return (
    <img
      src={onDark ? "/brand/bizdara-logo-dark.png" : "/brand/bizdara-logo-light.png"}
      alt="BizDARA"
      className={`${className} w-auto`}
    />
  );
}
