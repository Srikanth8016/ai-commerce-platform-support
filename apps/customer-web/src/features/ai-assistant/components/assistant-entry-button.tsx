import * as React from "react";
import { Link, useLocation } from "react-router-dom";
import { MessageSquare } from "lucide-react";

import { Button } from "@/components/ui/button";

export function AssistantEntryButton(): React.JSX.Element | null {
  const location = useLocation();

  if (location.pathname === "/assistant") {
    return null;
  }

  return (
    <div className="fixed bottom-5 right-5 z-30">
      <Button
        asChild
        size="lg"
        className="h-12 rounded-full px-4 shadow-md"
      >
        <Link
          to="/assistant"
          aria-label="Open AI shopping and support assistant"
        >
          <MessageSquare className="h-4 w-4" aria-hidden="true" />
          <span className="hidden sm:inline">AI Assistant</span>
        </Link>
      </Button>
    </div>
  );
}
