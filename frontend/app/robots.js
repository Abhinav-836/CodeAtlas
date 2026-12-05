const SITE = "https://code-atlas-nine.vercel.app";

export default function robots() {
  return {
    // Scan results and shared reports are someone's code; keep them out of search.
    rules: { userAgent: "*", allow: "/", disallow: ["/results", "/reports", "/shared"] },
    sitemap: `${SITE}/sitemap.xml`,
  };
}
