import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Eye,
  EyeOff,
  IdCard,
  KeyRound,
  Leaf,
  Lock,
  Mail,
  Phone,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { BrandLogo } from "@/components/shared/BrandLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useToast } from "@/components/ui/toast";
import { useAuth } from "@/context/AuthContext";
import { api, ApiError } from "@/services/api";

function AuthShell({
  variant = "student",
  title,
  subtitle,
  children,
}: {
  variant?: "student" | "admin";
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  const isAdmin = variant === "admin";
  return (
    <div className={isAdmin ? "grid min-h-screen bg-forest-deep lg:grid-cols-2" : "grid min-h-screen bg-cream lg:grid-cols-2"}>
      {/* Left Brand Panel */}
      <div
        className={
          isAdmin
            ? "ai-grid-bg relative hidden flex-col justify-between overflow-hidden p-12 text-cream-light lg:flex border-r border-white/10"
            : "relative hidden flex-col justify-between overflow-hidden bg-forest p-12 text-cream-light lg:flex"
        }
      >
        <Link to="/">
          <BrandLogo variant="light" />
        </Link>

        <div className="relative z-10 max-w-md space-y-5">
          <Badge variant={isAdmin ? "amber" : "ai-live"}>
            {isAdmin ? <ShieldCheck className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5 text-amber-harvest" />}
            {isAdmin ? "Authorized Administrator Entry" : "Fresh Intelligence Student Portal"}
          </Badge>
          <h1 className="font-display text-4xl font-extrabold leading-tight">
            {isAdmin
              ? "Command center for zero-waste campus operations."
              : "Your campus canteen, intelligently connected."}
          </h1>
          <p className="text-sm leading-relaxed text-cream-light/75">
            {isAdmin
              ? "Manage live menus, recipes, inventory, order queues, food wastage logs, and human-approved AI recommendations securely."
              : "Pre-order freshly prepared meals, reserve pickup slots between lectures, track orders live, and dine sustainably."}
          </p>
        </div>

        <div className="relative z-10 flex items-center gap-3 text-xs text-sage-light">
          <Leaf className="h-4 w-4 text-amber-harvest" />
          <span>SmartCanteen AI · Sustainable Campus Dining</span>
        </div>
        {!isAdmin && (
          <>
            <div className="pointer-events-none absolute -right-24 top-1/4 h-80 w-80 rounded-full bg-sage/20 blur-3xl" />
            <div className="pointer-events-none absolute -bottom-24 left-12 h-72 w-72 rounded-full bg-amber-harvest/15 blur-3xl" />
          </>
        )}
      </div>

      {/* Right Form Panel */}
      <div className="flex flex-col items-center justify-center p-6 sm:p-10">
        <div className="mb-8 lg:hidden">
          <Link to="/">
            <BrandLogo variant={isAdmin ? "light" : "dark"} />
          </Link>
        </div>
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md rounded-3xl border border-cream-border bg-white p-8 shadow-card"
        >
          <div className="mb-6 space-y-1.5">
            <h2 className="font-display text-2xl font-extrabold text-forest">{title}</h2>
            <p className="text-sm text-charcoal-muted">{subtitle}</p>
          </div>
          {children}
        </motion.div>
        <div className="mt-6 flex items-center gap-4 text-xs font-semibold">
          <Link
            to="/"
            className={isAdmin ? "text-sage-light hover:text-white" : "text-charcoal-muted hover:text-forest"}
          >
            ← Back to Home
          </Link>
          <span className={isAdmin ? "text-white/25" : "text-cream-border"}>|</span>
          <Link
            to={isAdmin ? "/login" : "/admin/login"}
            className={isAdmin ? "text-amber-harvest hover:underline" : "text-forest hover:underline"}
          >
            {isAdmin ? "Student Login" : "Admin Login"}
          </Link>
        </div>
      </div>
    </div>
  );
}

function PasswordInput({
  id,
  value,
  onChange,
  placeholder,
  autoComplete,
  error,
}: {
  id: string;
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  autoComplete?: string;
  error?: string;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="space-y-1">
      <div className="relative">
        <Lock className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
        <Input
          id={id}
          type={visible ? "text" : "password"}
          required
          autoComplete={autoComplete}
          className="pl-10 pr-10"
          placeholder={placeholder}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-label={visible ? "Hide password" : "Show password"}
          className="absolute right-3 top-1/2 -translate-y-1/2 text-charcoal-subtle transition-colors hover:text-forest"
        >
          {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {error && <p className="text-xs font-medium text-danger">{error}</p>}
    </div>
  );
}

export function LoginPage() {
  const { login, sessionExpiredMessage, clearSessionNotice } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberSession, setRememberSession] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    clearSessionNotice();
    if (!email.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    setSubmitting(true);
    try {
      const user = await login(email, password, rememberSession);
      toast({
        title: `Welcome back, ${user.full_name.split(" ")[0]}!`,
        description: `Authorized as ${user.role}.`,
        variant: "success",
      });
      if (user.role === "ADMIN") {
        navigate("/admin", { replace: true });
      } else {
        navigate(from && from.startsWith("/student") ? from : "/student", { replace: true });
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      variant="student"
      title="Student Sign In"
      subtitle="Access your pre-orders, pickup slots, and saved favorites."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {(error || sessionExpiredMessage) && (
          <div className="rounded-xl border border-danger/30 bg-danger-tint px-4 py-3 text-xs font-medium text-danger">
            {error ?? sessionExpiredMessage}
          </div>
        )}

        <div className="space-y-1.5">
          <Label htmlFor="login-email">Email address</Label>
          <div className="relative">
            <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              className="pl-10"
              placeholder="you@campus.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="login-password">Password</Label>
            <Link to="/forgot-password" className="text-xs font-semibold text-forest hover:underline">
              Forgot password?
            </Link>
          </div>
          <PasswordInput
            id="login-password"
            value={password}
            onChange={setPassword}
            placeholder="Enter your password"
            autoComplete="current-password"
          />
        </div>

        <label className="flex cursor-pointer items-center gap-2 text-xs text-charcoal-muted">
          <input
            type="checkbox"
            checked={rememberSession}
            onChange={(e) => setRememberSession(e.target.checked)}
            className="h-4 w-4 rounded border-cream-border accent-forest"
          />
          Keep me signed in on this device
        </label>

        <Button type="submit" size="lg" className="w-full rounded-xl" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
          <ArrowRight className="h-4 w-4" />
        </Button>

        <div className="rounded-xl border border-cream-border bg-cream-light p-3 text-xs text-charcoal-muted">
          <p className="font-semibold text-forest">Demo Student Account (Local Dev)</p>
          <p className="mt-0.5">
            <code>aarav@smartcanteen.demo</code> / <code>StudentDemo@2026</code>
          </p>
        </div>

        <p className="pt-1 text-center text-sm text-charcoal-muted">
          New to SmartCanteen?{" "}
          <Link to="/register" className="font-semibold text-forest hover:underline">
            Create student account
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}

export function AdminLoginPage() {
  const { login, logout, sessionExpiredMessage, clearSessionNotice } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberSession, setRememberSession] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    clearSessionNotice();
    setSubmitting(true);
    try {
      const user = await login(email, password, rememberSession);
      if (user.role !== "ADMIN") {
        // Strictly reject non-admin credentials at the administrator portal
        await logout();
        setError("This account is not authorized for administrator access. Use the Student Login instead.");
        return;
      }
      toast({
        title: "Administrator Verified",
        description: `Welcome, ${user.full_name}.`,
        variant: "success",
      });
      navigate("/admin", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to authenticate administrator.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      variant="admin"
      title="Administrator Sign In"
      subtitle="Restricted access verified server-side via role-based authorization."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {(error || sessionExpiredMessage) && (
          <div className="rounded-xl border border-danger/30 bg-danger-tint px-4 py-3 text-xs font-medium text-danger">
            {error ?? sessionExpiredMessage}
          </div>
        )}

        <div className="space-y-1.5">
          <Label htmlFor="admin-email">Administrator email</Label>
          <div className="relative">
            <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              id="admin-email"
              type="email"
              required
              autoComplete="email"
              className="pl-10"
              placeholder="admin@smartcanteen.demo"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <Label htmlFor="admin-password">Password</Label>
            <Link to="/forgot-password" className="text-xs font-semibold text-forest hover:underline">
              Need help?
            </Link>
          </div>
          <PasswordInput
            id="admin-password"
            value={password}
            onChange={setPassword}
            placeholder="Enter admin password"
            autoComplete="current-password"
          />
        </div>

        <label className="flex cursor-pointer items-center gap-2 text-xs text-charcoal-muted">
          <input
            type="checkbox"
            checked={rememberSession}
            onChange={(e) => setRememberSession(e.target.checked)}
            className="h-4 w-4 rounded border-cream-border accent-forest"
          />
          Remember session on this workstation
        </label>

        <Button type="submit" size="lg" className="w-full rounded-xl" disabled={submitting}>
          <ShieldCheck className="h-4 w-4" />
          {submitting ? "Verifying…" : "Sign in to Command Center"}
        </Button>

        <div className="rounded-xl border border-amber-harvest/40 bg-amber-tint p-3 text-xs text-charcoal-muted">
          <p className="font-semibold text-forest">Demo Admin Account (Local Dev Only)</p>
          <p className="mt-0.5">
            <code>admin@smartcanteen.demo</code> / <code>AdminDemo@2026</code>
          </p>
        </div>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [studentCode, setStudentCode] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const validate = (): boolean => {
    const errs: Record<string, string> = {};
    if (fullName.trim().length < 2) errs.fullName = "Full name must be at least 2 characters.";
    if (!email.includes("@")) errs.email = "Enter a valid campus email address.";
    if (phone.trim() && phone.replace(/\D/g, "").length < 8) {
      errs.phone = "Enter a valid phone number (at least 8 digits).";
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      errs.password = "Use at least 8 characters with both a letter and a number.";
    }
    if (confirmPassword !== password) errs.confirmPassword = "Passwords do not match.";
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setServerError(null);
    if (!validate()) return;

    setSubmitting(true);
    try {
      const user = await register({
        full_name: fullName.trim(),
        student_code: studentCode.trim() || undefined,
        email: email.trim(),
        phone: phone.trim() || undefined,
        password,
      });
      toast({
        title: "Account created!",
        description: `Welcome to SmartCanteen AI, ${user.full_name.split(" ")[0]}.`,
        variant: "success",
      });
      navigate("/student", { replace: true });
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Could not create account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      variant="student"
      title="Create Student Account"
      subtitle="Join SmartCanteen AI to pre-order meals and skip peak-hour lines."
    >
      <form onSubmit={handleSubmit} className="space-y-3.5" noValidate>
        {serverError && (
          <div className="rounded-xl border border-danger/30 bg-danger-tint px-4 py-3 text-xs font-medium text-danger">
            {serverError}
          </div>
        )}

        <div className="grid gap-3.5 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="reg-name">Full name</Label>
            <div className="relative">
              <UserIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
              <Input
                id="reg-name"
                required
                className="pl-9"
                placeholder="Aarav Sharma"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
            {fieldErrors.fullName && <p className="text-xs font-medium text-danger">{fieldErrors.fullName}</p>}
          </div>

          <div className="space-y-1">
            <Label htmlFor="reg-code">Student ID</Label>
            <div className="relative">
              <IdCard className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
              <Input
                id="reg-code"
                className="pl-9"
                placeholder="STU-2026-105"
                value={studentCode}
                onChange={(e) => setStudentCode(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="space-y-1">
          <Label htmlFor="reg-email">Campus email</Label>
          <div className="relative">
            <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              id="reg-email"
              type="email"
              required
              className="pl-10"
              placeholder="you@campus.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          {fieldErrors.email && <p className="text-xs font-medium text-danger">{fieldErrors.email}</p>}
        </div>

        <div className="space-y-1">
          <Label htmlFor="reg-phone">Phone number</Label>
          <div className="relative">
            <Phone className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              id="reg-phone"
              type="tel"
              className="pl-10"
              placeholder="+91 98765 43210"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
          {fieldErrors.phone && <p className="text-xs font-medium text-danger">{fieldErrors.phone}</p>}
        </div>

        <div className="space-y-1">
          <Label htmlFor="reg-password">Password</Label>
          <PasswordInput
            id="reg-password"
            value={password}
            onChange={setPassword}
            placeholder="8+ characters with letter & number"
            autoComplete="new-password"
            error={fieldErrors.password}
          />
        </div>

        <div className="space-y-1">
          <Label htmlFor="reg-confirm">Confirm password</Label>
          <PasswordInput
            id="reg-confirm"
            value={confirmPassword}
            onChange={setConfirmPassword}
            placeholder="Re-enter your password"
            autoComplete="new-password"
            error={fieldErrors.confirmPassword}
          />
        </div>

        <Button type="submit" size="lg" className="mt-1 w-full rounded-xl" disabled={submitting}>
          {submitting ? "Creating account…" : "Create Account"}
        </Button>

        <p className="pt-1 text-center text-sm text-charcoal-muted">
          Already registered?{" "}
          <Link to="/login" className="font-semibold text-forest hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [responseMsg, setResponseMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setResponseMsg(null);
    setSubmitting(true);
    try {
      const res = await api.forgotPassword(email.trim());
      setResponseMsg(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not process request.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      variant="student"
      title="Password Assistance"
      subtitle="Check password reset availability for your campus account."
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && (
          <div className="rounded-xl border border-danger/30 bg-danger-tint px-4 py-3 text-xs font-medium text-danger">
            {error}
          </div>
        )}
        {responseMsg && (
          <div className="rounded-xl border border-amber-harvest/40 bg-amber-tint px-4 py-3 text-xs leading-relaxed text-forest">
            {responseMsg}
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="fp-email">Registered email address</Label>
          <div className="relative">
            <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-charcoal-subtle" />
            <Input
              id="fp-email"
              type="email"
              required
              className="pl-10"
              placeholder="you@campus.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
        </div>
        <Button type="submit" size="lg" className="w-full rounded-xl" disabled={submitting}>
          <KeyRound className="h-4 w-4" />
          {submitting ? "Checking…" : "Request Reset Guidance"}
        </Button>
        <p className="text-center text-sm text-charcoal-muted">
          Remembered it?{" "}
          <Link to="/login" className="font-semibold text-forest hover:underline">
            Return to Sign In
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
