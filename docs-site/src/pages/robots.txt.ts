import type { APIRoute } from 'astro';

export const GET: APIRoute = ({ site }) => {
  const siteUrl = site?.href.replace(/\/$/, '') ?? '';

  const body = `# BMAD Method Documentation
# ${siteUrl}/
#
# This file controls web crawler access to the documentation site.

User-agent: *
Allow: /

# AI Crawlers - Welcome!
User-agent: GPTBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: CCBot
Allow: /

User-agent: anthropic-ai
Allow: /

User-agent: Claude-Web
Allow: /

User-agent: cohere-ai
Allow: /

# Sitemap and Plain-Text Docs Index
Sitemap: ${siteUrl}/sitemap-index.xml
# Plain-text index for AI agents: ${siteUrl}/docs-index.txt
`;

  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
