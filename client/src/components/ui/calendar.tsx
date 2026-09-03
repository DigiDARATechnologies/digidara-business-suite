import * as React from "react"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { DayPicker } from "react-day-picker"

import { cn } from "@/lib/utils"
import { buttonVariants } from "@/components/ui/button"

export type CalendarProps = React.ComponentProps<typeof DayPicker>

function Calendar({
  className,
  classNames,
  showOutsideDays = true,
  captionLayout = "dropdown",
  fromYear = 2020,
  toYear = 2035,
  ...props
}: CalendarProps) {
  return (
    <DayPicker
      captionLayout={captionLayout}
      fromYear={fromYear}
      toYear={toYear}
      showOutsideDays={showOutsideDays}
      className={cn("p-2", className)}
      classNames={{
        months: "flex flex-col sm:flex-row space-y-4 sm:space-x-4 sm:space-y-0",
        month: "space-y-4",
        caption: "flex justify-center pt-1 relative items-center mb-4 gap-2",
        month_caption: "flex justify-center pt-1 relative items-center mb-4 gap-1",
        caption_label: "text-sm font-black hidden",
        dropdowns: "flex gap-2 items-center justify-center font-bold text-sm bg-white/50 px-2 py-1 rounded-md",
        dropdown_month: "bg-transparent font-bold appearance-none cursor-pointer outline-none hover:text-blue-600 transition-colors",
        dropdown_year: "bg-transparent font-bold appearance-none cursor-pointer outline-none hover:text-blue-600 transition-colors",
        caption_dropdowns: "flex gap-2 font-bold",
        nav: "space-x-1 flex items-center hidden", 
        nav_button: cn(
          buttonVariants({ variant: "outline" }),
          "h-7 w-7 bg-transparent p-0 opacity-50 hover:opacity-100"
        ),
        button_previous: cn(
          buttonVariants({ variant: "outline" }),
          "h-7 w-7 bg-transparent p-0 opacity-50 hover:opacity-100 absolute left-1"
        ),
        nav_button_previous: "absolute left-1",
        button_next: cn(
          buttonVariants({ variant: "outline" }),
          "h-7 w-7 bg-transparent p-0 opacity-50 hover:opacity-100 absolute right-1"
        ),
        nav_button_next: "absolute right-1",
        table: "border-collapse space-y-1 mx-auto pb-2",
        month_grid: "border-collapse space-y-1 mx-auto pb-2",
        head_row: "",
        weekdays: "",
        head_cell: "text-[#6B7280] rounded-md w-9 font-black text-[11px] text-center uppercase tracking-wider pb-3",
        weekday: "text-[#6B7280] rounded-md w-9 font-black text-[11px] text-center uppercase tracking-wider pb-3",
        row: "mt-2",
        week: "mt-2",
        cell: "h-9 w-9 text-center text-sm p-0 relative [&:has([aria-selected].day-range-end)]:rounded-r-md [&:has([aria-selected].day-outside)]:bg-accent/50 [&:has([aria-selected])]:bg-accent first:[&:has([aria-selected])]:rounded-l-md last:[&:has([aria-selected])]:rounded-r-md focus-within:relative focus-within:z-20",
        day: "h-9 w-9 text-center text-[13px] font-bold p-0 relative focus-within:relative focus-within:z-20 transition-all hover:bg-slate-100 hover:text-[#1F2937] rounded-lg",
        day_button: cn(
          buttonVariants({ variant: "ghost" }),
          "h-9 w-9 p-0 font-bold text-[13px] hover:bg-slate-100 hover:text-[#1F2937] aria-selected:bg-blue-600 aria-selected:text-white transition-all rounded-lg"
        ),
        day_range_end: "day-range-end",
        range_end: "day-range-end",
        day_selected: "bg-blue-600 text-white hover:bg-blue-700 hover:text-white focus:bg-blue-600 focus:text-white rounded-lg shadow-md",
        selected: "bg-blue-600 text-white hover:bg-blue-700 hover:text-white focus:bg-blue-600 focus:text-white rounded-lg shadow-md font-black",
        day_today: "bg-blue-50 text-blue-600 font-black",
        today: "border-2 border-blue-600 text-blue-600 font-black rounded-lg",
        day_outside: "day-outside text-slate-300 aria-selected:bg-accent/50 aria-selected:text-muted-foreground",
        outside: "day-outside text-slate-300 aria-selected:bg-accent/50 aria-selected:text-muted-foreground font-normal",
        day_disabled: "text-muted-foreground opacity-50",
        disabled: "text-muted-foreground opacity-50",
        day_range_middle: "aria-selected:bg-accent aria-selected:text-accent-foreground",
        range_middle: "aria-selected:bg-accent aria-selected:text-accent-foreground",
        day_hidden: "invisible",
        hidden: "invisible",
        ...classNames,
      }}
      components={{
        Chevron: ({ orientation }) => {
          const Icon = orientation === "left" ? ChevronLeft : ChevronRight;
          return <Icon className="h-4 w-4" />;
        },
      }}
      {...props}
    />
  )
}
Calendar.displayName = "Calendar"

export { Calendar }
