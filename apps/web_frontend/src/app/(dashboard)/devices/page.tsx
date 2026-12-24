import Link from "next/link";
import { DevicesTable } from "./DevicesTable";

export default function DevicesPage() {
  return (
    <div className="container mx-auto p-6">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-3xl font-bold text-gray-800">Manage Devices</h1>
        <Link
          href="/devices/new"
          className="bg-indigo-600 text-white text-sm font-medium rounded-md px-4 py-2 hover:bg-indigo-700 transition-colors"
        >
          Add device
        </Link>
      </div>
      <DevicesTable />
    </div>
  );
}
