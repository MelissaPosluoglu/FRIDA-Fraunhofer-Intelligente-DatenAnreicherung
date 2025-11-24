/* eslint-disable @typescript-eslint/no-explicit-any */
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";
import { useLogin } from "@/hooks/auth/useLogin";

// Simple form model for react-hook-form
type LoginForm = {
  username: string;
  password: string;
};

export default function Login() {
  const navigate = useNavigate();
 // React Hook Form setup (register fields, handle submit, read errors/pending)
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>();

 // Login mutation hook (wraps API + store hydration)
  const { login, isPending } = useLogin();

// Submit handler: call mutation and redirect on success
  const onSubmit = handleSubmit(async (data) => {
    try {
      await login(data);
      navigate("/chatPage");
    } catch (err) {
      console.log(err);
    }
  });

  return (
    <div className="min-h-screen bg-white dark:bg-gray-950 flex flex-col justify-center items-center px-4">
      {/* Back arrow */}
      <div className="absolute top-6 left-6">
        <Link
          to="/"
          className="flex items-center justify-center h-12 w-12 rounded-full bg-teal-600 text-white shadow-md hover:bg-teal-700 transition-all duration-200"
          aria-label="Zurück zur Startseite"
        >
          <ArrowLeft className="h-6 w-6" />
        </Link>
      </div>

      <div className="w-full max-w-md space-y-5 text-center">
        {/* Logo */}
        <img src="/images/logo.jpg" alt="FRIDA Logo" className="mx-auto h-56" />

        {/* Login Form */}
        <form
          onSubmit={onSubmit}
          className="space-y-4 border border-teal-600 rounded-xl p-6 shadow-md bg-gray-50 dark:bg-gray-900"
        >
          <h2 className="text-lg font-semibold text-teal-700 dark:text-teal-400">
            Anmelden
          </h2>

          {/* Username Field */}
          <div className="flex flex-col text-left">
            <label
              htmlFor="username"
              className="mb-1 text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Username <span className="text-red-500">*</span>
            </label>
            <Input
              id="username"
              {...register("username", {
                required: true,
              })}
              placeholder="Username"
              className={
                errors.username
                  ? "border-red-500 focus:ring-red-500 focus:border-red-500"
                  : ""
              }
            />
            {errors.username && (
              <p className="mt-1 text-red-600 text-sm">
                Username ist erforderlich
              </p>
            )}
          </div>

          {/* Password Field */}
          <div className="flex flex-col text-left">
            <label
              htmlFor="password"
              className="mb-1 text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Passwort <span className="text-red-500">*</span>
            </label>
            <Input
              id="password"
              type="password"
              {...register("password", {
                required: true,
              })}
              placeholder="Passwort"
              className={
                errors.password
                  ? "border-red-500 focus:ring-red-500 focus:border-red-500"
                  : ""
              }
            />
            {errors.password && (
              <p className="mt-1 text-red-600 text-sm">
                Passwort ist erforderlich
              </p>
            )}
          </div>

          {/* Forgot Password Link */}
          <div className="text-right text-sm">
            <Link
              to="/forgot-password"
              className="text-teal-600 hover:underline transition-all duration-200"
            >
              Passwort vergessen?
            </Link>
          </div>

          {/* Submit Button */}
          <Button
            type="submit"
            className="w-full bg-teal-600 hover:bg-teal-700 text-white transition-all duration-200"
            disabled={isSubmitting || isPending}
          >
            {isPending ? "Logging in…" : "Log In"}
          </Button>
        </form>

        {/* Registration Link */}
        <div className="pt-2">
          <Link
            to="/register"
            className="inline-block border border-teal-600 text-teal-600 px-4 py-2 rounded-md text-sm font-medium hover:bg-teal-50 transition-all duration-200"
          >
            Noch kein Konto? Jetzt registrieren
          </Link>
        </div>
      </div>
    </div>
  );
}
