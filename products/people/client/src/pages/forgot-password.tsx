import { useState } from "react";
import { useLocation } from "wouter";
import { Loader2, Eye, EyeOff, ShieldCheck, Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function ForgotPassword() {
    const [, setLocation] = useLocation();
    const [email, setEmail] = useState(() => new URLSearchParams(window.location.search).get("email") || "");
    const [challengeId, setChallengeId] = useState("");
    const [otp, setOtp] = useState("");
    const [newPassword, setNewPassword] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [isPending, setIsPending] = useState(false);
    const [step, setStep] = useState(1); // 1: Email, 2: OTP + Password
    const { toast } = useToast();

    const handleRequestOTP = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsPending(true);
        try {
            const res = await fetchWithAuth("/api/forgot-password", {
                method: "POST",
                body: JSON.stringify({ email }),
            });

            const data = await res.json();
            if (!res.ok) throw new Error(data.error || data.message || "Failed to request OTP");

            toast({
                title: "Reset requested",
                description: data.message,
            });
            setChallengeId(data.challenge_id);
            setOtp("");
            setStep(2);
        } catch (error: any) {
            toast({
                title: "Request failed",
                description: error.message,
                variant: "destructive",
            });
        } finally {
            setIsPending(false);
        }
    };

    const handleResetPassword = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsPending(true);
        try {
            const res = await fetchWithAuth("/api/reset-password-now", {
                method: "POST",
                body: JSON.stringify({ 
                    token: otp,
                    email,
                    challenge_id: challengeId,
                    password: newPassword 
                }),
            });

            const data = await res.json();
            if (!res.ok) throw new Error(data.error || data.message || "Failed to reset password");

            toast({
                title: "Password Updated",
                description: "Your password has been changed successfully. You can now log in.",
            });
            setLocation("/login");
        } catch (error: any) {
            toast({
                title: "Reset failed",
                description: error.message,
                variant: "destructive",
            });
        } finally {
            setIsPending(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center relative overflow-hidden bg-[#F8F6F1]">
            {/* Background design */}
            <div className="absolute top-0 right-0 w-[600px] h-[600px] bg-[#4A7BF0]/5 rounded-full blur-[120px] pointer-events-none" />
            <div className="absolute bottom-0 left-0 w-[500px] h-[500px] bg-[#4A7BF0]/5 rounded-full blur-[110px] pointer-events-none" />

            <div className="w-full max-w-md px-6 relative z-10">
                <div className="bg-white/90 backdrop-blur-2rem border border-[#E5E7EB] shadow-[0_20px_60px_rgba(0,0,0,0.3)] rounded-[2.5rem] p-10 relative overflow-hidden">
                    <div className="mb-8 text-center flex flex-col items-center">
                        <div className="p-3 bg-transparent rounded-[1.5rem] border border-[#E5E7EB] shadow-sm  mb-6 hover:scale-105 transition-all duration-500">
                             <img src="/DD logo.jpg" alt="DigiDARA Logo" style={{ height: '80px', width: 'auto', objectFit: 'contain' }} className="rounded-xl" />
                        </div>
                        <h1 className="text-2xl font-black tracking-tight text-[#1F2937] mb-1 uppercase font-display">
                            {step === 1 ? "Reset Password" : "Verify OTP"}
                        </h1>
                        <p className="text-[#6B7280] text-sm font-medium">
                            {step === 1 ? "Enter your email to receive a secure code" : "Enter the 6-digit code sent to you"}
                        </p>
                    </div>

                    {step === 1 ? (
                        <form onSubmit={handleRequestOTP} className="space-y-6">
                            <div className="space-y-2">
                                <label className="text-xs font-black text-[#6B7280] uppercase tracking-widest flex items-center gap-2">
                                    <Mail size={12} /> Email Address
                                </label>
                                <Input
                                    id="email"
                                    type="email"
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                    className="w-full h-12 px-4 bg-[#F8F6F1] rounded-xl border border-[#E5E7EB] focus:border-[#4A7BF0] focus:ring-2 focus:ring-[#4A7BF0]/10 text-[#1F2937] placeholder:text-[#6B7280]/50 text-sm font-medium"
                                    placeholder="user@company.com"
                                    required
                                />
                            </div>

                            <Button
                                type="submit"
                                className="w-full h-12 rounded-xl bg-[#4A7BF0] text-white font-black text-xs uppercase tracking-[0.2em] shadow-lg shadow-[#4A7BF0]/25 hover:bg-[#2456E5] transition-all duration-300 border-none"
                                disabled={isPending}
                            >
                                {isPending ? (
                                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Processing...</>
                                ) : (
                                    "Request OTP"
                                )}
                            </Button>
                        </form>
                    ) : (
                        <form onSubmit={handleResetPassword} className="space-y-6">
                            <div className="space-y-2">
                                <label className="text-xs font-black text-[#6B7280] uppercase tracking-widest flex items-center gap-2">
                                    <ShieldCheck size={12} /> 6-Digit OTP
                                </label>
                                <Input
                                    id="otp"
                                    type="text"
                                    maxLength={6}
                                    value={otp}
                                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                                    className="w-full h-12 px-4 bg-[#F8F6F1] rounded-xl border border-[#E5E7EB] focus:border-[#4A7BF0] focus:ring-2 focus:ring-[#4A7BF0]/10 text-center tracking-[1em] text-lg font-bold text-[#4A7BF0]"
                                    placeholder="000000"
                                    required
                                />
                            </div>

                            <div className="space-y-2">
                                <label className="text-xs font-black text-[#6B7280] uppercase tracking-widest">New Password</label>
                                <div className="relative">
                                    <Input
                                        id="newPassword"
                                        type={showPassword ? "text" : "password"}
                                        value={newPassword}
                                        onChange={(e) => setNewPassword(e.target.value)}
                                        className="w-full h-12 px-4 bg-[#F8F6F1] rounded-xl border border-[#E5E7EB] focus:border-[#4A7BF0] focus:ring-2 focus:ring-[#4A7BF0]/10 text-[#1F2937] placeholder:text-[#6B7280]/50 text-sm font-medium pr-12"
                                        placeholder="••••••••"
                                        required
                                        minLength={8}
                                    />
                                    <button
                                        type="button"
                                        onClick={() => setShowPassword(!showPassword)}
                                        className="absolute right-4 top-1/2 -translate-y-1/2 text-[#6B7280] hover:text-[#4A7BF0] transition-colors"
                                    >
                                        {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                                    </button>
                                </div>
                            </div>

                            <Button
                                type="submit"
                                className="w-full h-12 rounded-xl bg-[#059669] text-white font-black text-xs uppercase tracking-[0.2em] shadow-lg shadow-[#059669]/25 hover:bg-[#047857] transition-all duration-300 border-none"
                                disabled={isPending}
                            >
                                {isPending ? (
                                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Updating...</>
                                ) : (
                                    "Verify & Reset"
                                )}
                            </Button>
                            
                            <button 
                                type="button" 
                                onClick={() => setStep(1)}
                                className="w-full text-[10px] font-bold text-[#6B7280] uppercase tracking-widest hover:text-[#4A7BF0] transition-colors"
                            >
                                ← Resend OTP
                            </button>
                        </form>
                    )}

                    <div className="mt-8 text-center">
                        <p className="text-[10px] font-bold text-[#6B7280] uppercase tracking-widest">
                            Remember your password?{" "}
                            <button type="button" onClick={() => setLocation("/login")} className="text-[#4A7BF0] hover:text-[#4A7BF0]/80 font-black border-b border-[#4A7BF0]/30 pb-0.5 transition-colors">
                                Sign In
                            </button>
                        </p>
                    </div>

                    <div className="mt-6 pt-6 border-t border-[#E5E7EB] text-center">
                        <p className="text-[9px] font-bold text-[#6B7280] uppercase tracking-[0.3em]">Secure Platform by DigiDARA Technologies</p>
                    </div>
                </div>
            </div>
        </div>
    );
}
