import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function AttendancePenalty() {
    return (
        <Layout>
            <div className="mb-6">
                <h1 className="text-2xl font-bold text-[var(--text-primary)]">Penalty Management</h1>
                <p className="text-muted-foreground mt-1">Manage attendance penalties and deductions.</p>
            </div>
            <Card>
                <CardHeader>
                    <CardTitle>Coming Soon</CardTitle>
                </CardHeader>
                <CardContent>
                    <p>This page is currently under development.</p>
                </CardContent>
            </Card>
        </Layout>
    );
}
