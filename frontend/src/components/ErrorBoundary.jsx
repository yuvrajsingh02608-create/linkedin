import { Component } from "react";
import { Button, Card, EmptyState } from "./ui";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "An unexpected error occurred." };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="app-main">
          <Card narrow>
            <EmptyState
              title="Something went wrong"
              description={this.state.message}
              action={
                <Button
                  variant="primary"
                  onClick={() => {
                    this.setState({ hasError: false, message: "" });
                    window.location.assign("/jobs");
                  }}
                >
                  Back to searches
                </Button>
              }
            />
          </Card>
        </main>
      );
    }
    return this.props.children;
  }
}
