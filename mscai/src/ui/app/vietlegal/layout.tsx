import type { Metadata } from "next";
import './upgrade-layout.css';

export const metadata: Metadata = {
  title: "VietLegal — Tra cứu pháp lý có nguồn",
  description: "Tra cứu văn bản doanh nghiệp, thương mại và án lệ; đọc và đối chiếu nguồn.",
};

export default function VietLegalLayout({ children }: { children: React.ReactNode }) {
  return <div className="vietlegal-upgrade-root">{children}</div>;
}
