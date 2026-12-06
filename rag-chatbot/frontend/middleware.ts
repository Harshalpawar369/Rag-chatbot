import { NextResponse, type NextRequest } from "next/server";

// Cheap routing guard only. The API validates the cookie on every request.
export function middleware(req: NextRequest) {
  const authed = req.cookies.has("rag_auth");
  const { pathname } = req.nextUrl;
  const go = (path: string) => NextResponse.redirect(new URL(path, req.url));
  if (pathname === "/") return go(authed ? "/dashboard" : "/register");
  if (pathname.startsWith("/dashboard") && !authed) return go("/login");
  return NextResponse.next();
}

export const config = { matcher: ["/", "/dashboard/:path*"] };
