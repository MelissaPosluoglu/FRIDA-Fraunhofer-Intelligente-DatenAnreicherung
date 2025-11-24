// src/pages/ToolsConfiguratorPage.tsx
// Prefills from query params: jobName, project, label, url, intervalMinutes, outputType

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router-dom";
import { useCreateScrapingTask } from "../hooks/tools/useScrapingTasks";

// Form field definitions
interface JobFormInputs {
  jobName: string;
  project?: string;
  label: string;
  url: string;
  intervalMinutes: number;
  outputType: "screenshot" | "pdf" | "subpages";
}

export default function ToolsConfiguratorPage() {
  // React Hook Form setup with defaults  
  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<JobFormInputs>({
    defaultValues: { intervalMinutes: 60, outputType: "screenshot" },
  });

  const [params] = useSearchParams();
  const { mutate, isPending } = useCreateScrapingTask();

  // Prefill form fields with query params (deep-link support)
  useEffect(() => {
    const qp = Object.fromEntries(params.entries());
    const interval = qp.intervalMinutes
      ? Number(qp.intervalMinutes)
      : undefined;
    const output = qp.outputType as JobFormInputs["outputType"] | undefined;

    // Populate form with provided query params (non-destructive defaults)
    if (qp.jobName || qp.project || qp.label || qp.url || interval || output) {
      reset((curr) => ({
        ...curr,
        jobName: qp.jobName ?? curr?.jobName ?? "",
        project: qp.project ?? curr?.project ?? "",
        label: qp.label ?? curr?.label ?? "",
        url: qp.url ?? curr?.url ?? "",
        intervalMinutes: interval ?? curr?.intervalMinutes ?? 60,
        outputType: output ?? curr?.outputType ?? "screenshot",
      }));
    }
  }, [params, reset]);

  // Submit → trigger API mutation
  const onSubmit = (data: JobFormInputs) => {
    mutate({
      name: data.jobName.trim(),
      project: data.project?.trim(),
      label: data.label.trim(),
      url: data.url.trim(),
      interval_minutes: data.intervalMinutes,
      output_type: data.outputType,
    });
  };

  return (
    <div className="min-h-screen bg-gray-50 py-16 px-4 md:px-24 lg:px-32">
      <div className="bg-white shadow-xl rounded-3xl p-12 max-w-5xl mx-auto space-y-10">
        {/* Page title */}
        <h1 className="text-4xl md:text-5xl font-bold text-[#3A9E8F] flex items-center gap-3">
          <span className="text-3xl">⚙️</span> Scraping Job konfigurieren
        </h1>

        {/* Main form */}
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-10">
          {/* Top row: jobName, project, label */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div>
              <label className="block mb-2 font-medium text-lg">Job-Name</label>
              <input
                {...register("jobName", {
                  required: "Job-Name ist erforderlich",
                })}
                className="w-full border border-gray-300 rounded-xl p-4 text-lg"
              />
              {errors.jobName && (
                <p className="text-red-500 text-sm mt-1">
                  {errors.jobName.message}
                </p>
              )}
            </div>

            <div>
              <label className="block mb-2 font-medium text-lg">
                Projekt / Zweck
              </label>
              <input
                {...register("project")}
                className="w-full border border-gray-300 rounded-xl p-4 text-lg"
              />
            </div>

            <div>
              <label className="block mb-2 font-medium text-lg">Label</label>
              <input
                {...register("label", { required: "Label ist erforderlich" })}
                className="w-full border border-gray-300 rounded-xl p-4 text-lg"
              />
              {errors.label && (
                <p className="text-red-500 text-sm mt-1">
                  {errors.label.message}
                </p>
              )}
            </div>
          </div>

          {/* Middle row: URL + interval */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <div>
              <label className="block mb-2 font-medium text-lg">URL</label>
              <input
                {...register("url", {
                  required: "URL ist erforderlich",
                  pattern: {
                    value:
                      /^https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\\+.~#?&//=]*)$/,
                    message: "Bitte geben Sie eine gültige URL ein",
                  },
                })}
                className="w-full border border-gray-300 rounded-xl p-4 text-lg"
              />
              {errors.url && (
                <p className="text-red-500 text-sm mt-1">
                  {errors.url.message}
                </p>
              )}
            </div>

            <div>
              <label className="block mb-2 font-medium text-lg">
                Intervall
              </label>
              <select
                {...register("intervalMinutes", {
                  required: "Intervall ist erforderlich",
                })}
                className="w-full border border-gray-300 rounded-xl p-4 text-lg"
              >
                <option value={1}>1 Minute</option>
                <option value={5}>5 Minuten</option>
                <option value={15}>15 Minuten</option>
                <option value={30}>30 Minuten</option>
                <option value={60}>1 Stunde</option>
                <option value={120}>2 Stunden</option>
                <option value={360}>6 Stunden</option>
                <option value={720}>12 Stunden</option>
                <option value={1440}>1 Tag</option>
                <option value={10080}>1 Woche</option>
              </select>
              {errors.intervalMinutes && (
                <p className="text-red-500 text-sm mt-1">
                  {errors.intervalMinutes.message}
                </p>
              )}
            </div>
          </div>

          {/* Output type radio group */}
          <fieldset className="space-y-4">
            <legend className="font-medium text-lg">Ausgabe-Typ</legend>
            <div className="flex items-center gap-12">
              {["screenshot", "pdf", "subpages"].map((type) => (
                <label key={type} className="flex items-center gap-3 text-lg">
                  <input
                    {...register("outputType")}
                    type="radio"
                    value={type}
                    className="h-5 w-5 accent-[#3A9E8F]"
                  />
                  {type.charAt(0).toUpperCase() + type.slice(1)}
                </label>
              ))}
            </div>
          </fieldset>

          {/* Submit button */}
          <button
            type="submit"
            disabled={isPending}
            className="w-full bg-[#3A9E8F] text-white text-xl font-semibold py-5 rounded-3xl shadow-lg hover:bg-teal-700 transition"
          >
            {isPending ? "Speichern..." : "Job speichern"}
          </button>
        </form>
      </div>
    </div>
  );
}
