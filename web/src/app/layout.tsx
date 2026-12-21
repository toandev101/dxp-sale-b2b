import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GrabFood VN — Dashboard Chuỗi Nhà Hàng B2B",
  description:
    "Thống kê danh sách nhà hàng và chuỗi thương hiệu có hơn 3 chi nhánh trên GrabFood Việt Nam.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="vi">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
