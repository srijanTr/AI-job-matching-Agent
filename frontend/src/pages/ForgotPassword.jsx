/** Public page for people who cannot sign in. */
import { Link } from 'react-router-dom';
import PasswordReset from '../components/PasswordReset';

export default function ForgotPassword() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-b from-brand-50 to-white px-4 py-8">
      <div className="w-full max-w-2xl space-y-4">
        <PasswordReset title="Reset your password" />
        <p className="text-center text-sm">
          <Link to="/login" className="font-semibold text-brand-600">Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
