import { useQuery } from "@tanstack/react-query";
import { Badge, Card, ConfigProvider, Flex, Layout, Space, Typography } from "antd";
import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

interface ReadinessResponse {
  status: string;
  checks: Record<string, string>;
}

async function fetchReadiness(): Promise<ReadinessResponse> {
  const { data } = await axios.get<ReadinessResponse>(`${API_BASE}/health/ready`);
  return data;
}

function statusBadge(value: string) {
  if (value === "ok") {
    return <Badge status="success" text="ok" />;
  }
  if (value.startsWith("error")) {
    return <Badge status="error" text={value} />;
  }
  if (value === "проверка...") {
    return <Badge status="processing" text={value} />;
  }
  return <Badge status="default" text={value} />;
}

export default function App() {
  const { data, isError, isLoading } = useQuery({
    queryKey: ["health", "ready"],
    queryFn: fetchReadiness,
    refetchInterval: 10_000,
  });

  const backendStatus = isError ? "error: недоступен" : isLoading ? "проверка..." : (data?.status ?? "unknown");

  return (
    <ConfigProvider>
      <Layout style={{ minHeight: "100vh" }}>
        <Layout.Header style={{ display: "flex", alignItems: "center" }}>
          <Typography.Title level={4} style={{ color: "#fff", margin: 0 }}>
            Custom MDM
          </Typography.Title>
        </Layout.Header>
        <Layout.Content style={{ padding: 24 }}>
          <Flex vertical gap={16} style={{ maxWidth: 640, margin: "0 auto" }}>
            <Card title="Состояние сервисов">
              <Flex vertical gap={8}>
                <Space>
                  <Typography.Text strong style={{ width: 120, display: "inline-block" }}>
                    Backend API
                  </Typography.Text>
                  {statusBadge(backendStatus)}
                </Space>
                {data?.checks !== undefined &&
                  Object.entries(data.checks).map(([name, value]) => (
                    <Space key={name}>
                      <Typography.Text style={{ width: 120, display: "inline-block" }}>{name}</Typography.Text>
                      {statusBadge(value)}
                    </Space>
                  ))}
              </Flex>
            </Card>
            <Typography.Text type="secondary">
              Health-check опрашивается каждые 10 секунд через {API_BASE}/health/ready
            </Typography.Text>
          </Flex>
        </Layout.Content>
      </Layout>
    </ConfigProvider>
  );
}
