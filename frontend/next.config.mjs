// Blocks other sites from framing the app (clickjacking), stops MIME sniffing
// and trims Referer headers. The CSP only sets directives that can't break
// Next.js scripts; a full script-src policy would need per-request nonces.
const securityHeaders = [
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'" },
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  // Old Vite routes kept working for anyone with a bookmark.
  async redirects() {
    return [
      { source: "/upload", destination: "/#start", permanent: true },
      { source: "/analyze", destination: "/#start", permanent: true },
    ];
  },
};

export default nextConfig;