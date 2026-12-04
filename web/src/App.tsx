import { useState } from "react";

import { useDocuments } from "./api/queries";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  MessageBubble,
  Modal,
  Skeleton,
  StreamingChatPanel,
  Toast,
} from "./components";

export default function App() {
  const [showModal, setShowModal] = useState(false);
  const [showToast, setShowToast] = useState(false);
  const documents = useDocuments();

  return (
    <div className="min-h-screen bg-surface-muted flex flex-col">
      <header className="bg-surface border-b border-gray-200 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-bold text-primary">Atlas Copilot</h1>
          <Badge variant="info">Day 8</Badge>
        </div>
        <nav className="flex gap-4 text-sm">
          <a href="#tickets" className="text-text hover:text-primary">
            Tickets
          </a>
          <a href="#documents" className="text-text hover:text-primary">
            Documents
          </a>
          <a href="#chat" className="text-text hover:text-primary">
            Chat
          </a>
        </nav>
      </header>

      <div className="flex flex-1">
        <aside className="w-64 bg-surface border-r border-gray-200 p-4 hidden md:block">
          <p className="text-sm font-semibold text-text mb-2">Filters</p>
          <ul className="text-sm text-gray-500 space-y-1">
            <li>• Open tickets</li>
            <li>• High severity</li>
            <li>• This week</li>
          </ul>
        </aside>

        <main className="flex-1 p-6 space-y-6">
          <Card title="Component showcase">
            <div className="flex flex-wrap gap-2 mb-4">
              <Button variant="primary" onClick={() => setShowToast(true)}>
                Show toast
              </Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="danger">Danger</Button>
              <Button variant="ghost">Ghost</Button>
            </div>
            <div className="flex gap-2 mb-4">
              <Badge variant="success">Active</Badge>
              <Badge variant="warning">Pending</Badge>
              <Badge variant="error">Failed</Badge>
              <Badge variant="info">New</Badge>
            </div>
            <MessageBubble role="user" content="Why is my VPN dropping?" />
            <MessageBubble
              role="assistant"
              content="Check the gateway logs and recent certificate renewals."
              citations={["DOC-1042"]}
            />
            <div className="mt-4">
              <Skeleton className="h-4 w-1/2" />
            </div>
          </Card>

          <Card title="Documents">
            {documents.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </div>
            ) : documents.isError ? (
              <EmptyState
                title="Could not load documents"
                description={documents.error.message}
              />
            ) : documents.data.length === 0 ? (
              <EmptyState
                title="No documents yet"
                description="Run POST /ingest on the API to load the corpus."
              />
            ) : (
              <ul className="text-sm text-gray-600 space-y-1">
                {documents.data.map((doc) => (
                  <li key={doc.id}>
                    <span className="font-medium text-text">{doc.title}</span>{" "}
                    <span className="text-gray-400">({doc.id})</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <div id="chat" className="space-y-2">
            <h2 className="text-lg font-semibold text-text">Chat</h2>
            <StreamingChatPanel title="Atlas Copilot" />
          </div>

          <Button variant="secondary" onClick={() => setShowModal(true)}>
            Open modal
          </Button>
        </main>
      </div>

      <Modal isOpen={showModal} onClose={() => setShowModal(false)} title="About Atlas Copilot">
        <p className="text-sm text-gray-600">
          Day 8 full-stack slice — typed OpenAPI client, TanStack Query caching, and an
          SSE-streamed chat answer with stop, retry, and a status line.
        </p>
      </Modal>

      {showToast ? (
        <Toast
          message="Ticket ingested successfully"
          variant="success"
          durationMs={4000}
          onDismiss={() => setShowToast(false)}
        />
      ) : null}
    </div>
  );
}
