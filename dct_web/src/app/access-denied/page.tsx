export default function AccessDenied() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center">
        <h1 className="text-2xl font-bold text-red-600">Access Denied</h1>
        <p className="mt-2 text-gray-600">You do not have permission to view this page.</p>
        <a href="/login" className="mt-4 inline-block text-blue-600 underline">
          Back to Login
        </a>
      </div>
    </div>
  );
}
