import { Routes, Route } from "react-router-dom";
import DevPage from "./pages/dev/DevPage";

import Home from "./pages/Home/Home";
import CustomerJoinQueue from "./pages/customer/access/CustomerJoinQueue";
import CustomerFindTicket from "./pages/customer/access/CustomerFindTicket";
import CustomerServiceInfo from "./pages/customer/interface/CustomerServiceInfo";
import CustomerJoinDetails from "./pages/customer/interface/CustomerJoinDetails";
import CustomerQueueStatus from "./pages/customer/interface/CustomerQueueStatus";
import Login from "./pages/login/Login";
import AdminSignup from "./pages/signup/admin/AdminSignup";
import StaffCode from "./pages/signup/staff/StaffCode/StaffCode";
import StaffSignup from "./pages/signup/staff/StaffSignup/StaffSignup";
import AdminDashboard from "./pages/admin/AdminDashboard";
import Services_Queues from "./pages/admin/Services_Queues";
import RequireAdmin from "./components/RequireAdmin/RequireAdmin";
import StaffDashboard from "./pages/staff/StaffDashboard";
import QueueConsole from "./pages/staff/QueueConsole";
import PageAccessibility from "./components/PageAccessibility/PageAccessibility";
import StaffAccess from "./pages/admin/StaffAccess";

function App() {
  return (
    <>
      <PageAccessibility />

      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/join-queue" element={<CustomerJoinQueue />} />
        <Route path="/find-ticket" element={<CustomerFindTicket />} />
        <Route path="/service-information" element={<CustomerServiceInfo />} />
        <Route path="/join-details" element={<CustomerJoinDetails />} />
        <Route path="/queue-status" element={<CustomerQueueStatus />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup/admin" element={<AdminSignup />} />
        <Route path="/signup/staff/staff_code" element={<StaffCode />} />
        <Route path="/signup/staff" element={<StaffSignup />} />

        {/* Check the Admin session before displaying these pages. */}
        <Route element={<RequireAdmin key="admin" />}>
          <Route path="/admin/AdminDashboard" element={<AdminDashboard />} />
          <Route path="/admin/Services_Queues" element={<Services_Queues />} />
          <Route path="/admin/StaffAccess" element={<StaffAccess />} />
        </Route>

        {/* Check the Staff session before displaying these pages. */}
        <Route element={<RequireAdmin key="staff" requiredRole="staff" />}>
          <Route path="/staff/StaffDashboard" element={<StaffDashboard />} />
          <Route path="/staff/queue-console/:queueId" element={<QueueConsole />} />
        </Route>

        {import.meta.env.DEV && (
          <Route path="/dev" element={<DevPage />} />
        )}

      </Routes>
    </>
  );
}

export default App;

//  #######################################################  \\
//                 ##Welcome to the Cloud##                  \\
//  #######################################################  \\
//                                                           \\
//    #the REST API webservice is located at:                \\
//      #https://turnflow-pvrh.onrender.com/                 \\