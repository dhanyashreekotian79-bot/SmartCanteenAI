import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface DemandPoint {
  label: string;
  actual: number;
  forecast: number;
}

export interface WastagePoint {
  reason: string;
  loss: number;
}

export function DemandForecastChart({ data }: { data: DemandPoint[] }) {
  return (
    <div className="h-[260px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="actualFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#173D30" stopOpacity={0.22} />
              <stop offset="95%" stopColor="#173D30" stopOpacity={0.01} />
            </linearGradient>
            <linearGradient id="forecastFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#6E9D72" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#6E9D72" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
          <XAxis dataKey="label" tick={{ fill: "#56665E", fontSize: 12 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: "#56665E", fontSize: 12 }} axisLine={false} tickLine={false} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#FFFFFF",
              borderColor: "#E3E9E5",
              borderRadius: "12px",
              fontSize: "12px",
              boxShadow: "0 8px 24px rgba(23,61,48,0.08)",
            }}
          />
          <Area
            type="monotone"
            dataKey="actual"
            name="Actual Orders"
            stroke="#173D30"
            strokeWidth={2.5}
            fill="url(#actualFill)"
          />
          <Area
            type="monotone"
            dataKey="forecast"
            name="AI Forecast"
            stroke="#6E9D72"
            strokeWidth={2.2}
            strokeDasharray="5 4"
            fill="url(#forecastFill)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WastageBarChart({ data }: { data: WastagePoint[] }) {
  return (
    <div className="h-[240px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 12, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E3E9E5" vertical={false} />
          <XAxis dataKey="reason" tick={{ fill: "#56665E", fontSize: 12 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: "#56665E", fontSize: 12 }} axisLine={false} tickLine={false} />
          <Tooltip
            cursor={{ fill: "#F5F1E7" }}
            contentStyle={{
              backgroundColor: "#FFFFFF",
              borderColor: "#E3E9E5",
              borderRadius: "12px",
              fontSize: "12px",
            }}
          />
          <Bar dataKey="loss" name="Est. Loss (₹)" fill="#E9A45B" radius={[8, 8, 0, 0]} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
