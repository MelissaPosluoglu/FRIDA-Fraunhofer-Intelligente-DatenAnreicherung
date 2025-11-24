import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";

// Simple team list shown in the grid below
const students = [
  "Melissa",
  "Hristo",
  "Leo",
  "Elia",
  "Faris",
  "Friedrich",
  "Gülsen",
  "Jessica",
];

export default function About() {
  return (
    // Page shell with light/dark support
    <section className="min-h-screen bg-white text-gray-900 dark:bg-gray-900 dark:text-white transition-colors duration-300">
      {/* Hero */}
      <div className="text-center py-16 px-4 md:px-20 bg-gradient-to-b from-green-100 to-white dark:from-green-800 dark:to-gray-900">
        <h1 className="text-5xl font-extrabold text-green-700 dark:text-green-400">
          About Us
        </h1>
        <p className="mt-4 text-gray-700 dark:text-gray-200 max-w-2xl mx-auto text-lg">
          We build AI-driven solutions that empower businesses to automate data
          extraction and unlock real insights — fast, secure, and smart.
        </p>
      </div>

      {/* Core Values */}
      <div className="grid gap-10 px-6 py-16 md:grid-cols-3 md:px-20 bg-green-50 dark:bg-gray-800">
        <Card className="bg-white dark:bg-gray-900 shadow-md">
          <CardHeader>
            <CardTitle className="text-green-700 dark:text-green-400">
              🚀 Our Mission
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p>
              To simplify how people interact with unstructured data using
              intelligent automation and ethical AI systems.
            </p>
          </CardContent>
        </Card>

        <Card className="bg-white dark:bg-gray-900 shadow-md">
          <CardHeader>
            <CardTitle className="text-green-700 dark:text-green-400">
              🧠 Our Vision
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p>
              To lead the transformation of digital workflows through
              accessible, scalable, and secure AI tools.
            </p>
          </CardContent>
        </Card>

        <Card className="bg-white dark:bg-gray-900 shadow-md">
          <CardHeader>
            <CardTitle className="text-green-700 dark:text-green-400">
              💡 Why We Built This
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p>
              Data entry is tedious. Our solution lets humans focus on strategy,
              while AI handles the copy-paste.
            </p>
          </CardContent>
        </Card>
      </div>

     {/* Team grid: maps names to simple cards */}
      <div className="px-6 py-20 md:px-20 bg-white dark:bg-gray-900 text-center">
        <h2 className="text-3xl font-bold mb-8 text-green-700 dark:text-green-400">
          Meet the Team
        </h2>
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
          {students.map((name, index) => (
            <Card
              key={index}
              className="bg-green-100 dark:bg-green-900 text-gray-900 dark:text-white shadow-md"
            >
              <CardHeader>
                <CardTitle>{name}</CardTitle>
              </CardHeader>
              <CardContent>
                <p>Developer</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
