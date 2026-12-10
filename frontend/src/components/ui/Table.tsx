import React from "react";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

interface TableProps<T> {
  columns: Column<T>[];
  data: T[];
  rowKey: (row: T) => string | number;
  emptyMessage?: string;
}

export function Table<T>({
  columns,
  data,
  rowKey,
  emptyMessage = "No records available.",
}: TableProps<T>) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-clinical-border">
      <table className="w-full border-collapse text-left text-[14.5px]">
        <thead className="bg-clinical-panel/70 text-[12px] font-semibold text-clinical-subtle">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className={`border-b border-clinical-border px-4 py-3 ${col.className ?? ""}`}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-clinical-border bg-clinical-surface">
          {data.length === 0 ? (
            <tr>
              <td
                colSpan={columns.length}
                className="px-4 py-8 text-center text-sm text-clinical-muted"
              >
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row) => (
              <tr
                key={rowKey(row)}
                className="transition-colors hover:bg-clinical-panel/60"
              >
                {columns.map((col) => (
                  <td key={col.key} className={`px-4 py-3.5 align-middle ${col.className ?? ""}`}>
                    {col.render(row)}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
