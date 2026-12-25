/** @type {import('next').NextConfig} */
const nextConfig = {
  images: {
    unoptimized: false,
  },
  async rewrites() {
    return [
      {
<<<<<<< HEAD
        source: "/api/v1/:path*",
        destination: "http://127.0.0.1:8000/api/v1/:path*",
      },
      {
        source: "/uploads/:path*",
        destination: "http://127.0.0.1:8000/uploads/:path*",
=======
        source: "/api/:path*",
        destination: "http://127.0.0.1:8000/api/:path*",
>>>>>>> 933c7f59fa6ca64cde23cfe8eeeca7585a5fe503
      },
    ];
  },
};

export default nextConfig;
