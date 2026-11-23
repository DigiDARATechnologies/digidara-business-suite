import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Sparkles, Upload, FileText, CheckCircle2, XCircle, User, Mail, Phone, RefreshCw, Briefcase, Award } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

export default function RecruitmentMatch() {
  const [jobTitle, setJobTitle] = useState("");
  const [jobDesc, setJobDesc] = useState("");
  const [resumeFile, setResumeFile] = useState<File | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [currentEval, setCurrentEval] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const fetchHistory = async () => {
    try {
      setLoadingHistory(true);
      const res = await fetchWithAuth("/api/ai/recruitment/evaluations?limit=20");
      if (res.ok) {
        const json = await res.json();
        if (json.success) {
          setHistory(json.data || []);
        }
      }
    } catch (e) {
      console.error("Failed to load candidate evaluations", e);
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const handleEvaluate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resumeFile) {
      toast.error("Please upload a resume file (PDF or DOCX)");
      return;
    }
    if (!jobTitle.trim() || !jobDesc.trim()) {
      toast.error("Please provide both Job Title and Job Description");
      return;
    }

    try {
      setEvaluating(true);
      setCurrentEval(null);

      const formData = new FormData();
      formData.append("resume", resumeFile);
      formData.append("job_title", jobTitle.trim());
      formData.append("job_description", jobDesc.trim());

      const res = await fetchWithAuth("/api/ai/recruitment/parse-and-match", {
        method: "POST",
        body: formData,
      });

      const json = await res.json();
      if (res.ok && json.success && json.data) {
        setCurrentEval(json.data);
        toast.success(`Evaluated ${json.data.candidate_name}: ${json.data.match_percentage}% Match`);
        fetchHistory();
      } else {
        toast.error(json.message || "Failed to parse and evaluate resume.");
      }
    } catch (e: any) {
      toast.error(e.message || "Network error during resume evaluation.");
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <Layout>
      <div className="space-y-8 pb-16">
        {/* Header */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              <Sparkles className="h-6 w-6" />
            </span>
            <div>
              <h1 className="text-2xl font-black text-slate-900 tracking-tight">AI Resume Parser & Skill Match</h1>
              <p className="text-xs text-slate-500 font-medium mt-0.5">
                Automated parsing of candidate CVs against target Job Descriptions with objective skill scoring
              </p>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={fetchHistory} disabled={loadingHistory} className="text-xs">
            <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${loadingHistory ? "animate-spin" : ""}`} />
            Refresh Evaluations
          </Button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Input Form */}
          <div className="lg:col-span-5 space-y-6">
            <Card className="rounded-2xl border-slate-200 shadow-xs">
              <CardHeader>
                <CardTitle className="text-base font-bold flex items-center gap-2">
                  <Upload className="h-4 w-4 text-indigo-600" />
                  Evaluate Candidate
                </CardTitle>
                <CardDescription className="text-xs">
                  Upload a candidate CV (.pdf, .docx) and specify the role requirements
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleEvaluate} className="space-y-4">
                  <div className="space-y-1.5">
                    <label className="text-xs font-bold text-slate-700">Target Job Title</label>
                    <Input
                      placeholder="e.g. Senior Frontend Developer"
                      value={jobTitle}
                      onChange={(e) => setJobTitle(e.target.value)}
                      required
                      className="text-xs"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-bold text-slate-700">Job Description / Required Skills</label>
                    <Textarea
                      placeholder="Paste key skills, qualifications, and role responsibilities..."
                      value={jobDesc}
                      onChange={(e) => setJobDesc(e.target.value)}
                      rows={5}
                      required
                      className="text-xs resize-none"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-xs font-bold text-slate-700">Candidate Resume (PDF or DOCX)</label>
                    <div className="border-2 border-dashed border-slate-200 hover:border-indigo-400 rounded-xl p-4 text-center cursor-pointer transition-all bg-slate-50/50">
                      <input
                        type="file"
                        id="resume-file"
                        accept=".pdf,.docx,.doc"
                        onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                        className="hidden"
                      />
                      <label htmlFor="resume-file" className="cursor-pointer block">
                        <FileText className="h-8 w-8 text-slate-400 mx-auto mb-1.5" />
                        <span className="text-xs font-bold text-indigo-600 block">
                          {resumeFile ? resumeFile.name : "Click to select resume file"}
                        </span>
                        <span className="text-[10px] text-slate-400 block mt-0.5">
                          PDF, DOCX up to 10 MB
                        </span>
                      </label>
                    </div>
                  </div>

                  <Button
                    type="submit"
                    disabled={evaluating}
                    className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs py-5 rounded-xl shadow-xs"
                  >
                    {evaluating ? (
                      <>
                        <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                        Extracting & Matching Skills...
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-4 w-4 mr-2" />
                        Parse & Match Candidate
                      </>
                    )}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Evaluation Result View */}
          <div className="lg:col-span-7 space-y-6">
            {evaluating ? (
              <Card className="rounded-2xl border-indigo-100 bg-indigo-50/20 p-8 text-center animate-pulse">
                <Sparkles className="h-8 w-8 text-indigo-500 mx-auto mb-3 animate-spin" />
                <h3 className="font-bold text-slate-800 text-sm">Evaluating Candidate Profile</h3>
                <p className="text-xs text-slate-500 mt-1">Analyzing skills, experience, and role alignment...</p>
              </Card>
            ) : currentEval ? (
              <Card className="rounded-2xl border-indigo-200 bg-gradient-to-br from-indigo-50/30 via-white to-slate-50 shadow-sm overflow-hidden">
                <CardHeader className="border-b border-indigo-100 bg-white/60 pb-4">
                  <div className="flex items-center justify-between gap-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <CardTitle className="text-lg font-bold text-slate-900">{currentEval.candidate_name}</CardTitle>
                        <Badge className="bg-indigo-100 text-indigo-800 border-indigo-200 text-xs">
                          {currentEval.job_title || jobTitle}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-4 text-xs text-slate-500 mt-1">
                        {currentEval.candidate_email && (
                          <span className="flex items-center gap-1">
                            <Mail className="h-3 w-3 text-slate-400" />
                            {currentEval.candidate_email}
                          </span>
                        )}
                        {currentEval.candidate_phone && (
                          <span className="flex items-center gap-1">
                            <Phone className="h-3 w-3 text-slate-400" />
                            {currentEval.candidate_phone}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="text-right">
                      <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Match Score</p>
                      <p className="text-3xl font-black text-indigo-600">{currentEval.match_percentage}%</p>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-5 pt-5">
                  {/* Summary */}
                  <div className="p-3.5 rounded-xl bg-indigo-50/60 border border-indigo-100 text-xs text-slate-800 leading-relaxed">
                    <p className="font-bold text-indigo-900 mb-1 flex items-center gap-1.5">
                      <Award className="h-4 w-4 text-indigo-600" />
                      Executive Assessment
                    </p>
                    {currentEval.evaluation_summary}
                  </div>

                  {/* Matched & Missing Skills */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div className="p-3.5 rounded-xl border border-emerald-100 bg-emerald-50/40 space-y-2">
                      <p className="text-xs font-bold text-emerald-800 flex items-center gap-1">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        Matched Skills
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {(currentEval.matched_skills || []).map((s: string, idx: number) => (
                          <Badge key={idx} variant="outline" className="bg-white border-emerald-300 text-emerald-800 text-[11px]">
                            {s}
                          </Badge>
                        ))}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl border border-rose-100 bg-rose-50/40 space-y-2">
                      <p className="text-xs font-bold text-rose-800 flex items-center gap-1">
                        <XCircle className="h-3.5 w-3.5 text-rose-600" />
                        Gaps / Missing Skills
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {(currentEval.missing_skills || []).map((s: string, idx: number) => (
                          <Badge key={idx} variant="outline" className="bg-white border-rose-300 text-rose-800 text-[11px]">
                            {s}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <Card className="rounded-2xl border-slate-200 bg-white p-8 text-center text-slate-400">
                <Briefcase className="h-10 w-10 mx-auto mb-2 text-slate-300" />
                <h4 className="font-bold text-slate-700 text-sm">No Active Evaluation</h4>
                <p className="text-xs text-slate-400 mt-0.5">Upload a candidate resume on the left to review the AI skill assessment.</p>
              </Card>
            )}

            {/* Past Evaluations Table */}
            <Card className="rounded-2xl border-slate-200 shadow-xs">
              <CardHeader className="pb-3">
                <CardTitle className="text-sm font-bold">Past Candidate Evaluations</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                {history.length > 0 ? (
                  <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
                    {history.map((ev) => (
                      <div key={ev.id} className="p-4 flex items-center justify-between hover:bg-slate-50 transition-colors">
                        <div>
                          <p className="text-xs font-bold text-slate-900">{ev.candidate_name}</p>
                          <p className="text-[11px] text-slate-400">{ev.job_title} • {ev.candidate_email || "No email"}</p>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className={`text-xs font-black px-2 py-0.5 rounded-md ${
                            ev.match_percentage >= 70 ? "bg-emerald-100 text-emerald-800" :
                            ev.match_percentage >= 50 ? "bg-amber-100 text-amber-800" : "bg-rose-100 text-rose-800"
                          }`}>
                            {ev.match_percentage}%
                          </span>
                          <Button size="sm" variant="ghost" onClick={() => setCurrentEval(ev)} className="text-xs text-indigo-600">
                            View
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="p-6 text-xs text-slate-400 text-center">No past candidate evaluations recorded yet.</p>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}
