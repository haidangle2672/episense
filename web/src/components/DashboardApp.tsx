import RequireAuth from './RequireAuth';
import Shell from './dashboard/Shell';

export default function DashboardApp() {
    return (
        <RequireAuth>
            <Shell />
        </RequireAuth>
    );
}