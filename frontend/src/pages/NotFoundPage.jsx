import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Card, EmptyState } from "../components/ui";

export default function NotFoundPage() {
  const navigate = useNavigate();

  useEffect(() => {
    document.title = "Page Not Found · Talent Finder";
  }, []);

  return (
    <Card narrow>
      <EmptyState
        title="404 — Page not found"
        description="The page you are looking for does not exist or may have moved."
        action={
          <Button variant="primary" onClick={() => navigate("/jobs")}>
            Back to searches
          </Button>
        }
      />
    </Card>
  );
}
