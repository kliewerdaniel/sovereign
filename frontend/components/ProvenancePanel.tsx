"use client";

import React from "react";

interface ProvenancePanelProps {
  provenance: {
    source_documents: string[];
    activated_personas: string[];
    flagged_claims: string[];
  };
}

export default function ProvenancePanel({ provenance }: ProvenancePanelProps) {
  return (
    <div className="bg-[#1a1a1a] border border-gray-800 rounded-lg p-4 space-y-4">
      <h3 className="text-xs font-medium text-gray-400 uppercase">Provenance</h3>

      {provenance.activated_personas.length > 0 && (
        <div>
          <div className="text-xs text-gray-500 mb-2">Activated Personas</div>
          <div className="flex flex-wrap gap-1">
            {provenance.activated_personas.map((persona, i) => (
              <span
                key={i}
                className="text-xs bg-sovereign-900/50 text-sovereign-300 px-2 py-0.5 rounded"
              >
                {persona}
              </span>
            ))}
          </div>
        </div>
      )}

      {provenance.source_documents.length > 0 && (
        <div>
          <div className="text-xs text-gray-500 mb-2">Source Documents</div>
          <div className="space-y-1">
            {provenance.source_documents.map((doc, i) => (
              <div key={i} className="text-xs text-gray-400 truncate">
                {doc}
              </div>
            ))}
          </div>
        </div>
      )}

      {provenance.flagged_claims.length > 0 && (
        <div>
          <div className="text-xs text-red-400 mb-2">Flagged Claims</div>
          <div className="space-y-1">
            {provenance.flagged_claims.map((claim, i) => (
              <div
                key={i}
                className="text-xs text-red-300/80 bg-red-900/20 p-2 rounded"
              >
                {claim}
              </div>
            ))}
          </div>
        </div>
      )}

      {provenance.source_documents.length === 0 &&
        provenance.activated_personas.length === 0 &&
        provenance.flagged_claims.length === 0 && (
          <div className="text-xs text-gray-500">No provenance data available</div>
        )}
    </div>
  );
}