import type { NextConfig } from "next";

const nextConfig: NextConfig = {
	agentRules: false,
	async rewrites() {
		const apiOrigin = process.env.INCIDENT_API_ORIGIN ?? "http://127.0.0.1:8000";
		const healthcoreOrigin = process.env.HEALTHCORE_API_ORIGIN ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
		return [
			{
				source: "/api/healthcore/:path*",
				destination: `${healthcoreOrigin}/:path*`,
			},
			{
				source: "/api/incidents/:path*",
				destination: `${apiOrigin}/api/incidents/:path*`,
			},
		];
	},
};

export default nextConfig;