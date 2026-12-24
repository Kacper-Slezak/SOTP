// src/app/(dashboard)/layout.tsx
import AuthGuard from "@/components/AuthGuard";
import ClientLayout from "@/components/ui/ClientLayout";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <AuthGuard>
      <ClientLayout>{children}</ClientLayout>
    </AuthGuard>
  );
}
