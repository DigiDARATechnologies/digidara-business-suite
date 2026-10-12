/** The DigiDARA Business wordmark. Both files have a transparent background, so the logo sits directly on the
 *  navbar in either theme with no white box; the dark file uses lighter blues so the lettering stays readable
 *  on a dark navbar. `dark:` follows the app theme (<html data-theme>), not the OS setting. */
export function BrandLogo({ className = "h-10" }: { className?: string }) {
  return (
    <>
      <img
        src="/automation/brand/digidara-business-logo-light.png"
        alt="DigiDARA Business"
        width={1575}
        height={489}
        className={`${className} w-auto dark:hidden`}
      />
      <img
        src="/automation/brand/digidara-business-logo-dark.png"
        alt=""
        aria-hidden="true"
        width={1575}
        height={489}
        className={`${className} hidden w-auto dark:block`}
      />
    </>
  );
}
