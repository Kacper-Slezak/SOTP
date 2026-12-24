"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { fetchDevices } from "@/lib/api";

const PAGE_SIZE = 5;
const COLUMNS = ["Name", "IP", "Type", "Vendor", "Active"];

export function DevicesTable() {
  const [offset, setOffset] = useState(0);

  const { data, error, isPending, isError, isFetching, refetch } = useQuery({
    queryKey: ["devices", { limit: PAGE_SIZE, offset }],
    queryFn: () => fetchDevices(PAGE_SIZE, offset),
    placeholderData: keepPreviousData, // keep the old page while loading the next
  });

  if (isError) {
    return (
      <div
        role="alert"
        className="bg-white border border-red-200 rounded-xl p-6 text-sm text-red-700"
      >
        <p className="mb-3">Could not load devices: {error.message}</p>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          Try again
        </Button>
      </div>
    );
  }

  const total = data?.total_count ?? 0;
  const shown = data?.items.length ?? 0;

  return (
    <div className="bg-white border border-gray-200 rounded-xl shadow-sm">
      <Table>
        <TableHeader>
          <TableRow>
            {COLUMNS.map((column) => (
              <TableHead key={column} className="px-4 text-gray-500">
                {column}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {isPending &&
            Array.from({ length: PAGE_SIZE }, (_, row) => (
              <TableRow key={row} data-testid="skeleton-row">
                {COLUMNS.map((column) => (
                  <TableCell key={column} className="px-4 py-3">
                    <div className="h-4 w-24 bg-gray-200 rounded animate-pulse" />
                  </TableCell>
                ))}
              </TableRow>
            ))}

          {data?.items.map((device) => (
            <TableRow key={device.id}>
              <TableCell className="px-4 py-3 font-medium text-gray-900">
                {device.name}
              </TableCell>
              <TableCell className="px-4 py-3 font-mono">
                {device.ip_address}
              </TableCell>
              <TableCell className="px-4 py-3 capitalize">
                {device.device_type}
              </TableCell>
              <TableCell className="px-4 py-3">{device.vendor}</TableCell>
              <TableCell className="px-4 py-3">
                <span
                  className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                    device.is_active
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-gray-100 text-gray-600"
                  }`}
                >
                  {device.is_active ? "Yes" : "No"}
                </span>
              </TableCell>
            </TableRow>
          ))}

          {data && shown === 0 && (
            <TableRow>
              <TableCell
                colSpan={COLUMNS.length}
                className="px-4 py-8 text-center text-gray-500"
              >
                No devices yet.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>

      <div className="flex items-center justify-between border-t border-gray-200 px-4 py-3 text-sm text-gray-600">
        <span>
          {shown > 0 && data
            ? `${data.offset + 1}–${data.offset + shown} of ${total}`
            : `${total} devices`}
        </span>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={offset === 0 || isFetching}
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={offset + PAGE_SIZE >= total || isFetching}
            onClick={() => setOffset(offset + PAGE_SIZE)}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
