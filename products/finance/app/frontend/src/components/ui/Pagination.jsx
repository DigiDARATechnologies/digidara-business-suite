import React from "react";
import { FiChevronLeft, FiChevronRight, FiChevronsLeft, FiChevronsRight } from "react-icons/fi";

export default function Pagination({
  currentPage = 1,
  totalItems = 0,
  pageSize = 10,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = [10, 25, 50, 100],
  className = "",
}) {
  const totalPages = Math.ceil(totalItems / pageSize) || 1;
  const startItem = totalItems === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const endItem = Math.min(currentPage * pageSize, totalItems);

  // Generate page numbers with ellipses for large page counts
  const getPageNumbers = () => {
    const pages = [];
    const maxVisible = 5;

    if (totalPages <= maxVisible + 2) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else {
      pages.push(1);
      let start = Math.max(2, currentPage - 1);
      let end = Math.min(totalPages - 1, currentPage + 1);

      if (currentPage <= 3) {
        end = 4;
      } else if (currentPage >= totalPages - 2) {
        start = totalPages - 3;
      }

      if (start > 2) pages.push("...");
      for (let i = start; i <= end; i++) pages.push(i);
      if (end < totalPages - 1) pages.push("...");
      pages.push(totalPages);
    }
    return pages;
  };

  if (totalItems === 0) return null;

  return (
    <div className={`flex flex-col gap-4 rounded-b-2xl border-t border-[#D9DCE6] bg-[#F8F9FC] px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between ${className}`}>
      {/* Left: Info & Items per page dropdown */}
      <div className="flex flex-wrap items-center gap-3 text-xs font-semibold text-slate-600">
        <span>
          Showing <strong className="text-slate-950">{startItem}</strong> to <strong className="text-slate-950">{endItem}</strong> of <strong className="text-slate-950">{totalItems}</strong> entries
        </span>

        {onPageSizeChange && (
          <div className="flex items-center gap-1.5 ml-2 border-l border-slate-300 pl-3">
            <label htmlFor="pageSizeSelect" className="text-slate-500 font-medium">Per page:</label>
            <select
              id="pageSizeSelect"
              value={pageSize}
              onChange={(e) => {
                onPageSizeChange(Number(e.target.value));
                onPageChange(1);
              }}
              className="h-8 rounded-lg border border-[#D4D7E1] bg-white px-2 text-xs font-bold text-slate-800 outline-none focus:border-[#6D4AFF] focus:ring-2 focus:ring-[#6D4AFF]/18 cursor-pointer"
            >
              {pageSizeOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Right: Page navigation controls */}
      <div className="flex items-center gap-1">
        {/* First Page */}
        <button
          onClick={() => onPageChange(1)}
          disabled={currentPage === 1}
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#D4D7E1] bg-white text-slate-600 transition hover:bg-[#EDE8FF] hover:text-[#5640D4] disabled:opacity-40 disabled:hover:bg-white disabled:hover:text-slate-600 disabled:cursor-not-allowed cursor-pointer"
          title="First Page"
        >
          <FiChevronsLeft size={15} />
        </button>

        {/* Previous Page */}
        <button
          onClick={() => onPageChange(currentPage - 1)}
          disabled={currentPage === 1}
          className="flex h-8 items-center gap-1 rounded-lg border border-[#D4D7E1] bg-white px-2.5 text-xs font-bold text-slate-600 transition hover:bg-[#EDE8FF] hover:text-[#5640D4] disabled:opacity-40 disabled:hover:bg-white disabled:hover:text-slate-600 disabled:cursor-not-allowed cursor-pointer"
          title="Previous Page"
        >
          <FiChevronLeft size={15} /> Prev
        </button>

        {/* Numeric Page Buttons */}
        <div className="flex items-center gap-1 mx-1">
          {getPageNumbers().map((page, idx) => (
            page === "..." ? (
              <span key={`ellipsis-${idx}`} className="px-1.5 text-xs font-bold text-slate-400">...</span>
            ) : (
              <button
                key={page}
                onClick={() => onPageChange(page)}
                className={`flex h-8 min-w-[32px] items-center justify-center rounded-lg px-2 text-xs font-extrabold transition cursor-pointer ${
                  currentPage === page
                    ? "bg-[#6D4AFF] text-white shadow-sm"
                    : "border border-[#D4D7E1] bg-white text-slate-700 hover:bg-[#EDE8FF] hover:text-[#5640D4]"
                }`}
              >
                {page}
              </button>
            )
          ))}
        </div>

        {/* Next Page */}
        <button
          onClick={() => onPageChange(currentPage + 1)}
          disabled={currentPage >= totalPages}
          className="flex h-8 items-center gap-1 rounded-lg border border-[#D4D7E1] bg-white px-2.5 text-xs font-bold text-slate-600 transition hover:bg-[#EDE8FF] hover:text-[#5640D4] disabled:opacity-40 disabled:hover:bg-white disabled:hover:text-slate-600 disabled:cursor-not-allowed cursor-pointer"
          title="Next Page"
        >
          Next <FiChevronRight size={15} />
        </button>

        {/* Last Page */}
        <button
          onClick={() => onPageChange(totalPages)}
          disabled={currentPage >= totalPages}
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#D4D7E1] bg-white text-slate-600 transition hover:bg-[#EDE8FF] hover:text-[#5640D4] disabled:opacity-40 disabled:hover:bg-white disabled:hover:text-slate-600 disabled:cursor-not-allowed cursor-pointer"
          title="Last Page"
        >
          <FiChevronsRight size={15} />
        </button>
      </div>
    </div>
  );
}
