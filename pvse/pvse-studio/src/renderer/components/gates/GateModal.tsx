import { useState, useEffect } from 'react';
import { X, CheckCircle2, AlertCircle, Edit, ChevronDown, AlertTriangle, Info } from 'lucide-react';
import { createPortal } from 'react-dom';

type SectionStatus = 'pending' | 'approved' | 'changes_requested' | 'rejected';

interface GateModalProps {
  isOpen: boolean;
  onClose: () => void;
  onApprove: () => void;
  gateNumber: 1 | 2 | 3;
  title: string;
  description: string;
  sections: GateSection[];
  preferenceImpact?: {
    learnedPatterns: string[];
    willApplyTo: string[];
    confidence: number;
  };
}

interface GateSection {
  id: string;
  title: string;
  component: React.ReactNode;
  required: boolean;
  collapsible: boolean;
  status?: SectionStatus;
}

export function GateModal({
  isOpen,
  onClose,
  onApprove,
  gateNumber,
  title,
  description,
  sections,
  preferenceImpact,
}: GateModalProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set());
  const [sectionStatus, setSectionStatus] = useState<Record<string, SectionStatus>>({});

  useEffect(() => {
    if (isOpen) {
      const expanded = new Set(sections.map(s => s.id));
      setExpandedSections(expanded);
      const initialStatus: Record<string, SectionStatus> = {};
      sections.forEach(s => { initialStatus[s.id] = 'pending'; });
      setSectionStatus(initialStatus);
    }
  }, [isOpen, sections]);

  if (!isOpen) return null;

  const allApproved = sections.every(s => sectionStatus[s.id] === 'approved');

  const handleApproveAll = () => {
    onApprove();
    onClose();
  };

  const handleReject = () => {
    onClose();
  };

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal */}
      <div className="relative w-full max-w-4xl max-h-[90vh] bg-background rounded-xl border shadow-xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-start justify-between border-b p-4 bg-background/95 backdrop-blur">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center">
              <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5 text-primary">
                <rect x="2" y="2" width="20" height="20" rx="2" />
                <path d="M12 22V12" />
                <path d="M12 10V4" />
                <path d="M8 10H16" />
              </svg>
            </div>
            <div>
              <h2 className="text-lg font-semibold">Gate {gateNumber}: {title}</h2>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Preference Impact Preview */}
        {preferenceImpact && (
          <div className="border-b p-4 bg-amber-500/10 border-amber-500/20">
            <div className="flex items-start gap-3">
              <Info className="h-4 w-4 text-amber-600 mt-0.5" />
              <div>
                <p className="text-sm font-medium text-amber-800">Learning Impact</p>
                <p className="text-xs text-amber-700 mt-1">
                  This decision will teach the system: {preferenceImpact.learnedPatterns.join(', ')}.
                  Applied to: {preferenceImpact.willApplyTo.join(', ')}.
                  Confidence: {Math.round(preferenceImpact.confidence * 100)}%
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Sections */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {sections.map((section) => {
            const isExpanded = expandedSections.has(section.id);
            const status = sectionStatus[section.id] || 'pending';

            return (
              <div
                key={section.id}
                className={`rounded-lg border ${
                  status === 'approved' ? 'border-green-500/30 bg-green-500/5' :
                  status === 'changes_requested' ? 'border-yellow-500/30 bg-yellow-500/5' :
                  status === 'rejected' ? 'border-amber-500/40 bg-amber-500/5' :
                  'border-border bg-card'
                }`}
              >
                <button
                  onClick={() => {
                    setExpandedSections(prev => {
                      const next = new Set(prev);
                      if (next.has(section.id)) next.delete(section.id);
                      else next.add(section.id);
                      return next;
                    });
                  }}
                  className="w-full flex items-center justify-between p-3 hover:bg-accent/50 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <ChevronDown
                      className={`h-4 w-4 transition-transform ${isExpanded ? 'rotate-180' : ''}`}
                    />
                    <span className="font-medium">{section.title}</span>
                    {section.required && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-primary/10 text-primary">Required</span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 text-xs rounded-full ${
                      status === 'approved' ? 'bg-green-100 text-green-700' :
                      status === 'changes_requested' ? 'bg-yellow-100 text-yellow-700' :
                      status === 'rejected' ? 'bg-amber-100 text-amber-800' :
                      'bg-gray-100 text-gray-700'
                    }`}>
                      {status.replace('_', ' ')}
                    </span>
                    {section.required && status === 'pending' && (
                      <AlertTriangle className="h-3 w-3 text-yellow-500" />
                    )}
                  </div>
                </button>

                {isExpanded && (
                  <div className="p-3 border-t animate-in">
                    {section.component}
                    <div className="mt-3 flex items-center gap-2 pt-3 border-t">
                      {status !== 'approved' && (
                        <button
                          onClick={() => setSectionStatus(prev => ({ ...prev, [section.id]: 'approved' }))}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-white bg-green-600 rounded hover:bg-green-700"
                        >
                          <CheckCircle2 className="h-3 w-3" /> Approve
                        </button>
                      )}
                      {status !== 'changes_requested' && (
                        <button
                          onClick={() => setSectionStatus(prev => ({ ...prev, [section.id]: 'changes_requested' }))}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-yellow-700 bg-yellow-100 rounded hover:bg-yellow-200"
                        >
                          <Edit className="h-3 w-3" /> Request Changes
                        </button>
                      )}
                      {status !== 'rejected' && (
                        <button
                          onClick={() => setSectionStatus(prev => ({ ...prev, [section.id]: 'rejected' }))}
                          className="inline-flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-amber-800 bg-amber-100 rounded hover:bg-amber-200"
                        >
                          <AlertCircle className="h-3 w-3" /> Reject
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Actions */}
        <div className="border-t p-4 flex items-center justify-end gap-3">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium rounded-md border hover:bg-accent"
          >
            Cancel
          </button>
          <button
            onClick={handleReject}
            className="px-4 py-2 text-sm font-medium rounded-md bg-amber-100 text-amber-800 hover:bg-amber-200"
          >
            <AlertCircle className="h-3 w-3 mr-1" /> Reject All
          </button>
          <button
            onClick={() => { /* onRequestChanges */ }}
            className="px-4 py-2 text-sm font-medium rounded-md bg-yellow-100 text-yellow-700 hover:bg-yellow-200"
          >
            <Edit className="h-3 w-3 mr-1" /> Request Changes
          </button>
          <button
            onClick={handleApproveAll}
            disabled={!allApproved}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-primary rounded hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <CheckCircle2 className="h-3 w-3" /> Approve All
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
}