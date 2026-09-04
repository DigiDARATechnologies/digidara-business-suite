import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
    Table,
    TableBody,
    TableCell,
    TableHead,
    TableHeader,
    TableRow,
} from "@/components/ui/table";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { ChevronLeft, Filter, Search, ChevronLeft as ChevronLeftIcon, ChevronRight as ChevronRightIcon, ChevronsLeft, ChevronsRight } from "lucide-react";
import { Link } from "wouter";

export default function LoanAdvanceRequest() {
    return (
        <Layout>
            <div className="bg-[#F8F6F1] rounded-3xl border border-[#E5E7EB] p-10 min-h-[calc(100vh-10rem)] shadow-sm flex flex-col items-center justify-center">
                <p className="text-[#6B7280] font-black uppercase tracking-[0.4em] opacity-50">Module Coming Soon</p>
            </div>
        </Layout>
    );
}
