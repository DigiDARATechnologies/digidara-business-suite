/** The DigiDARA Automation wordmark. Both files have a transparent background, so the logo sits directly on the
 *  navbar in either theme with no white box; the dark file uses lighter blues so the lettering stays readable
 *  on a dark navbar. `dark:` follows the app theme (<html data-theme>), not the OS setting. Pass `onDark` for
 *  surfaces that are always dark (the dashboard sidebar). */
export function BrandLogo({ className = "h-10", onDark = false }: { className?: string; onDark?: boolean }) {
  return (
    <>
      <img
        src="/brand/digidara-automation-logo-light.png"
        alt="DigiDARA Automation"
        width={1575}
        height={489}
        className={`${className} w-auto ${onDark ? "hidden" : "dark:hidden"}`}
      />
      <img
        src="/brand/digidara-automation-logo-dark.png"
        alt=""
        aria-hidden="true"
        width={1575}
        height={489}
        className={`${className} w-auto ${onDark ? "block" : "hidden dark:block"}`}
      />
    </>
  );
}
