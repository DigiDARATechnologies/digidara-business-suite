import { NextRequest, NextResponse } from "next/server";

const PUBLIC_PATHS = ["/", "/login", "/signup", "/forgot-password", "/reset-password", "/privacy", "/terms", "/data-deletion", "/help", "/refund", "/cookies", "/contact", "/pricing", "/features", "/use-cases", "/faq", "/website-ai-chatbot", "/whatsapp-ai-automation", "/instagram-ai-automation", "/facebook-messenger-ai-automation", "/auth/google/complete"];
const ADMIN_COOKIE = "admin_token";

export default function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  // The admin area has its own session cookie (set after the emailed code is verified).
  if (pathname === "/admin" || pathname.startsWith("/admin/")) {
    if (request.cookies.get(ADMIN_COOKIE)?.value) return NextResponse.next();
    return NextResponse.redirect(new URL("/login", request.url));
  }
  const isPublic = PUBLIC_PATHS.includes(pathname) || pathname.startsWith("/platform/") || pathname.startsWith("/use-cases/") || pathname.startsWith("/features/") || pathname.startsWith("/_next") || pathname.startsWith("/api");
  if (isPublic) return NextResponse.next();

  const hasSession = Boolean(request.cookies.get("session_token")?.value);
  if (!hasSession) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", pathname + request.nextUrl.search);
    return NextResponse.redirect(loginUrl);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)"],
};
