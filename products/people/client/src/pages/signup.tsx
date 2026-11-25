import { useState } from "react";
import { Redirect, useLocation } from "wouter";
import { Loader2, Eye, EyeOff, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { useAuth } from "@/hooks/use-auth-hook";
import { Link } from "wouter";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function Signup() {
    const [, setLocation] = useLocation();
    const { user } = useAuth();
    const [username, setUsername] = useState("");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [isRegistering, setIsRegistering] = useState(false);
    const { toast } = useToast();

    if (user) {
        if (user.role === "Administrator" || user.role === "Admin") {
            return <Redirect to="/dashboard" />;
        } else {
            return <Redirect to="/employee/dashboard" />;
        }
    }

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setIsRegistering(true);
        try {
            const res = await fetchWithAuth("/api/signup", {
                method: "POST",
                body: JSON.stringify({ username, email, password }),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.message || data.error || "Failed to create account");
            toast({ title: "Account Created!", description: "You have successfully signed up. Please log in." });
            setLocation("/login");
        } catch (error: any) {
            toast({ title: "Sign up failed", description: error.message || "An unexpected error occurred.", variant: "destructive" });
        } finally {
            setIsRegistering(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center relative overflow-hidden bg-[var(--bg-main)]">
            {/* Background blobs */}
            <div className="absolute top-0 right-0 w-[600px] h-[600px] bg-[var(--primary)]/10 rounded-full blur-[120px] pointer-events-none" />
            <div className="absolute bottom-0 left-0 w-[500px] h-[500px] bg-[var(--primary)]/5 rounded-full blur-[110px] pointer-events-none" />

            <div className="w-full max-w-md px-6 relative z-10">
                <div className="bg-[var(--bg-card)] backdrop-blur-2xl border border-[var(--border)] shadow-[0_20px_60px_rgba(15, 30, 77,0.1)] rounded-[2.5rem] p-10 relative overflow-hidden">
                    {/* Top accent */}
                    <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-transparent via-[var(--primary)]/60 to-transparent rounded-t-[2.5rem]" />

                    <div className="mb-8 text-center flex flex-col items-center">
                        <img src="/DD logo.jpg" alt="DigiDARA Logo" style={{ height: '100px', width: 'auto', objectFit: 'contain' }} className="mb-6" />
                        <h1 className="text-5xl font-black tracking-tight text-[var(--heading)] mb-1 uppercase font-display">
                            Join <span className="text-[var(--primary)]">DigiDARA People</span>
                        </h1>
                        <p className="text-[var(--text-secondary)] text-sm font-medium">Your administrator provides an activation link to join</p>
                    </div>

                    <form onSubmit={handleSubmit} className="space-y-5">
                        <div className="space-y-2">
                            <label className="text-xs font-black text-[var(--text-secondary)] uppercase tracking-widest">Username</label>
                            <Input
                                id="username"
                                type="text"
                                value={username}
                                onChange={(e) => setUsername(e.target.value)}
                                className="w-full h-12 px-4 bg-white rounded-xl border border-[var(--border)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20 text-[var(--heading)] placeholder:text-[var(--text-secondary)]/50 text-sm font-medium"
                                placeholder="e.g. john_doe"
                                required
                            />
                        </div>

                        <div className="space-y-2">
                            <label className="text-xs font-black text-[var(--text-secondary)] uppercase tracking-widest">Work Email</label>
                            <Input
                                id="email"
                                type="email"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                className="w-full h-12 px-4 bg-white rounded-xl border border-[var(--border)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20 text-[var(--heading)] placeholder:text-[var(--text-secondary)]/50 text-sm font-medium"
                                placeholder="john@company.com"
                                required
                            />
                        </div>

                        <div className="space-y-2">
                            <label className="text-xs font-black text-[var(--text-secondary)] uppercase tracking-widest">Password</label>
                            <div className="relative">
                                <Input
                                    id="password"
                                    type={showPassword ? "text" : "password"}
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                    className="w-full h-12 px-4 bg-white rounded-xl border border-[var(--border)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20 text-[var(--heading)] placeholder:text-[var(--text-secondary)]/50 text-sm font-medium pr-12"
                                    placeholder="••••••••"
                                    required
                                    minLength={6}
                                />
                                <button
                                    type="button"
                                    onClick={() => setShowPassword(!showPassword)}
                                    className="absolute right-4 top-1/2 -translate-y-1/2 text-[var(--text-secondary)] hover:text-[var(--primary)] transition-colors"
                                    aria-label={showPassword ? "Hide password" : "Show password"}
                                >
                                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                                </button>
                            </div>
                        </div>

                        <Button
                            type="submit"
                            className="w-full h-12 rounded-xl bg-gradient-to-r from-[var(--primary)] to-[var(--primary-hover)] text-white font-black text-xs uppercase tracking-[0.2em] shadow-lg shadow-[var(--primary)]/25 hover:shadow-xl transition-all duration-300 mt-2 border-none"
                            disabled={isRegistering}
                        >
                            {isRegistering ? (
                                <><Loader2 className="mr-2 h-4 w-4 animate-spin text-white" /> Registering...</>
                            ) : (
                                <><UserPlus className="mr-2 h-4 w-4 text-white" /> Create Account</>
                            )}
                        </Button>
                    </form>

                    <div className="mt-8 text-center">
                        <p className="text-[10px] font-bold text-[var(--text-secondary)] uppercase tracking-widest">
                            Already have an account?{" "}
                            <button type="button" onClick={() => setLocation("/login")} className="text-[var(--primary)] hover:text-[var(--primary-hover)] font-black border-b border-[var(--primary)]/30 pb-0.5 transition-colors">
                                Sign In
                            </button>
                        </p>
                    </div>

                    <div className="mt-6 pt-6 border-t border-[var(--border)] text-center">
                        <p className="text-[9px] font-bold text-[var(--text-secondary)] uppercase tracking-[0.3em] mb-3">Secure Platform by DigiDARA Technologies</p>
                        <p className="text-[8px] font-medium text-[var(--text-secondary)]/60 uppercase tracking-widest">
                            By signing up, you agree to our <Link href="/terms" className="text-[var(--primary)] hover:underline">Terms</Link> & <Link href="/privacy" className="text-[var(--primary)] hover:underline">Privacy Policy</Link>
                        </p>
                    </div>
                </div>
            </div>
        </div>
    );
}
