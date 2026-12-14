import { StaffGate } from "../features/auth/StaffGate";
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { MainLayout } from '../components/layout/MainLayout';
import { CustomerOrderPlaceholder } from '../features/customer/CustomerOrderPlaceholder';
import { KitchenDisplayPlaceholder } from '../features/kitchen/KitchenDisplayPlaceholder';
import { AdminDashboardPlaceholder } from '../features/admin/AdminDashboardPlaceholder';
import { OperationsPage } from '../features/operations/OperationsPage';
import { InventoryPage } from '../features/inventory/InventoryPage';
import { Link } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';

const NotFoundView: React.FC = () => (
  <div className="py-16 text-center max-w-md mx-auto space-y-4">
    <div className="w-12 h-12 rounded-full bg-rose-100 text-rose-700 flex items-center justify-center mx-auto">
      <AlertCircle className="w-6 h-6" />
    </div>
    <h1 className="text-2xl font-bold text-brand-plum">Page Not Found</h1>
    <p className="text-sm text-brand-muted">
      The requested route does not exist in DineFlow AI.
    </p>
    <div className="pt-2">
      <Link
        to="/"
        className="inline-flex items-center px-4 py-2 rounded-lg bg-brand-plum text-brand-cream text-sm font-medium hover:bg-brand-plum-light"
      >
        Return to Ordering
      </Link>
    </div>
  </div>
);

export const router = createBrowserRouter([
  {
    path: '/',
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <CustomerOrderPlaceholder />,
      },
      {
        path: 'kitchen',
        element: <StaffGate><KitchenDisplayPlaceholder /></StaffGate>,
      },
      {
        path: 'admin',
        element: <StaffGate><AdminDashboardPlaceholder /></StaffGate>,
      },
      { path: 'inventory', element: <StaffGate><InventoryPage /></StaffGate> },
      { path: 'operations', element: <StaffGate><OperationsPage /></StaffGate> },
      {
        path: '404',
        element: <NotFoundView />,
      },
      {
        path: '*',
        element: <Navigate to="/404" replace />,
      },
    ],
  },
]);
