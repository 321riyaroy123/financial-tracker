
import { useEffect, useState } from "react";
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  CalendarClock,
  ArrowUpRight,
  ArrowDownRight,
  RefreshCw,
} from "lucide-react";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

import api from "../services/api";

const money = (value) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value || 0));

const shortDate = (value) =>
  new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });

function StatCard({ title, value, subtitle, icon: Icon, color }) {
  return (
    <div className="bg-white rounded-2xl p-5 border border-gray-100 shadow-sm">
      <div className="flex items-center justify-between">
        <p className="text-sm text-gray-500">{title}</p>
        <div className={`p-2.5 rounded-xl ${color}`}>
          <Icon size={19} />
        </div>
      </div>
      <h2 className="text-2xl font-bold text-[#392B4B] mt-5">
        {money(value)}
      </h2>
      <p className="text-xs text-gray-400 mt-2">{subtitle}</p>
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function fetchDashboard() {
    try {
      setError("");
      const response = await api.get("/dashboard/overview");
      setData(response.data);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load dashboard data."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchDashboard();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-96">
        <p className="text-[#8056A8] font-medium">
          Preparing your financial overview...
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-2xl p-8 text-center">
        <p className="text-red-500 mb-4">{error}</p>
        <button
          onClick={fetchDashboard}
          className="bg-[#8056A8] text-white px-5 py-2 rounded-xl"
        >
          Try again
        </button>
      </div>
    );
  }

  const spending = data.spending_by_category || [];
  const budgets = data.budgets || [];
  const payments = data.upcoming_payments || [];
  const transactions = data.recent_transactions || [];

  const monthName = new Date(
    data.period.year,
    data.period.month - 1
  ).toLocaleString("en-IN", { month: "long" });

  return (
    <div className="max-w-7xl mx-auto space-y-8">
      {/* Page heading */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-gray-400">
            {monthName} {data.period.year}
          </p>
          <h1 className="text-3xl font-bold text-[#392B4B] mt-1">
            Financial overview
          </h1>
          <p className="text-gray-500 mt-2">
            Here's how your money is looking.
          </p>
        </div>

        <button
          onClick={fetchDashboard}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl border border-gray-200 bg-white text-sm text-gray-600 hover:bg-gray-50"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {/* Financial summary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          title="Total balance"
          value={data.total_balance}
          subtitle={`${data.account_count} financial account(s)`}
          icon={Wallet}
          color="bg-purple-50 text-purple-600"
        />

        <StatCard
          title="Monthly income"
          value={data.monthly_income}
          subtitle="Income received this month"
          icon={TrendingUp}
          color="bg-green-50 text-green-600"
        />

        <StatCard
          title="Monthly expenses"
          value={data.monthly_expenses}
          subtitle="Money spent this month"
          icon={TrendingDown}
          color="bg-pink-50 text-pink-600"
        />

        <StatCard
          title="Upcoming commitments"
          value={data.upcoming_total}
          subtitle="Due in the next 30 days"
          icon={CalendarClock}
          color="bg-orange-50 text-orange-600"
        />
      </div>

      {/* Net savings and projected balance */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-gradient-to-br from-[#8056A8] to-[#A77BC9] rounded-2xl p-6 text-white">
          <p className="text-sm text-purple-100">Monthly net cash flow</p>
          <h2 className="text-3xl font-bold mt-3">
            {money(data.monthly_net)}
          </h2>
          <p className="text-sm text-purple-100 mt-2">
            Income minus expenses this month
          </p>
        </div>

        <div className="bg-[#EAF3EB] rounded-2xl p-6">
          <p className="text-sm text-[#57745C]">
            Projected balance after upcoming payments
          </p>
          <h2 className="text-3xl font-bold text-[#315B3A] mt-3">
            {money(data.projected_balance_30_days)}
          </h2>
          <p className="text-sm text-[#64816B] mt-2">
            Simple 30-day projection
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <section className="bg-white rounded-2xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-lg font-bold text-[#392B4B]">
            Spending by category
          </h2>
          <p className="text-sm text-gray-400 mt-1">
            Where your money went this month
          </p>

          {spending.length === 0 ? (
            <p className="text-gray-400 text-sm py-16 text-center">
              No expenses recorded this month.
            </p>
          ) : (
            <div className="h-72 mt-5">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={spending}
                  layout="vertical"
                  margin={{ left: 10, right: 15 }}
                >
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis
                    type="number"
                    tickFormatter={(value) => `₹${value}`}
                    fontSize={11}
                  />
                  <YAxis
                    type="category"
                    dataKey="category"
                    width={90}
                    fontSize={12}
                  />
                  <Tooltip
                    formatter={(value) => [money(value), "Spent"]}
                  />
                  <Bar
                    dataKey="spent"
                    fill="#A77BC9"
                    radius={[0, 6, 6, 0]}
                    barSize={22}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="bg-white rounded-2xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-lg font-bold text-[#392B4B]">
            Budget progress
          </h2>
          <p className="text-sm text-gray-400 mt-1">
            Your spending against monthly limits
          </p>

          {budgets.length === 0 ? (
            <p className="text-gray-400 text-sm py-16 text-center">
              No budgets created for this month.
            </p>
          ) : (
            <div className="space-y-6 mt-6">
              {budgets.map((budget) => {
                const percentage = Math.max(
                  0,
                  Number(budget.percentage_used)
                );

                const overBudget = budget.is_over_budget;

                return (
                  <div key={budget.id}>
                    <div className="flex justify-between gap-3 mb-2">
                      <span className="text-sm font-medium text-gray-700">
                        {budget.category}
                      </span>
                      <span
                        className={`text-sm font-semibold ${
                          overBudget ? "text-red-500" : "text-gray-600"
                        }`}
                      >
                        {money(budget.spent)} / {money(budget.budget)}
                      </span>
                    </div>

                    <div className="h-2.5 bg-gray-100 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          overBudget ? "bg-red-400" : "bg-[#8EBB98]"
                        }`}
                        style={{
                          width: `${Math.min(percentage, 100)}%`,
                        }}
                      />
                    </div>

                    <p className="text-xs text-gray-400 mt-2">
                      {overBudget
                        ? `${money(Math.abs(Number(budget.remaining)))} over budget`
                        : `${money(budget.remaining)} remaining`}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* Transactions and upcoming payments */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <section className="bg-white rounded-2xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-lg font-bold text-[#392B4B]">
            Recent transactions
          </h2>

          <div className="mt-5 space-y-4">
            {transactions.length === 0 ? (
              <p className="text-sm text-gray-400 py-8 text-center">
                No transactions yet.
              </p>
            ) : (
              transactions.map((transaction) => {
                const isIncome = transaction.type === "income";

                return (
                  <div
                    key={transaction.id}
                    className="flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div
                        className={`p-2.5 rounded-xl ${
                          isIncome
                            ? "bg-green-50 text-green-600"
                            : "bg-pink-50 text-pink-600"
                        }`}
                      >
                        {isIncome ? (
                          <ArrowDownRight size={18} />
                        ) : (
                          <ArrowUpRight size={18} />
                        )}
                      </div>

                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-gray-700 truncate">
                          {transaction.description || transaction.category}
                        </p>
                        <p className="text-xs text-gray-400">
                          {transaction.category} · {shortDate(transaction.date)}
                        </p>
                      </div>
                    </div>

                    <p
                      className={`text-sm font-semibold whitespace-nowrap ${
                        isIncome ? "text-green-600" : "text-gray-700"
                      }`}
                    >
                      {isIncome ? "+" : "-"}
                      {money(transaction.amount)}
                    </p>
                  </div>
                );
              })
            )}
          </div>
        </section>

        <section className="bg-white rounded-2xl p-6 border border-gray-100 shadow-sm">
          <h2 className="text-lg font-bold text-[#392B4B]">
            Upcoming payments
          </h2>
          <p className="text-sm text-gray-400 mt-1">
            Your next financial commitments
          </p>

          <div className="mt-5 space-y-4">
            {payments.length === 0 ? (
              <p className="text-sm text-gray-400 py-8 text-center">
                No upcoming payments.
              </p>
            ) : (
              payments.map((payment) => (
                <div
                  key={payment.id}
                  className="flex items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3">
                    <div className="p-2.5 rounded-xl bg-purple-50 text-purple-600">
                      <CalendarClock size={18} />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-gray-700">
                        {payment.name}
                      </p>
                      <p className="text-xs text-gray-400">
                        {payment.category} · {shortDate(payment.next_payment_date)}
                      </p>
                    </div>
                  </div>

                  <p className="text-sm font-semibold text-gray-700">
                    {money(payment.amount)}
                  </p>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}