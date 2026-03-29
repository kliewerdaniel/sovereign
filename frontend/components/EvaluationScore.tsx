"use client";

import React from "react";

interface EvaluationScoreProps {
  evaluation: {
    composite_score: number;
    grounding_score: number;
    coherence_score: number;
    hallucination_penalty: number;
  };
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const percentage = Math.round(value * 100);
  const colorClass =
    value >= 0.7 ? "score-high" : value >= 0.4 ? "score-medium" : "score-low";
  const barColor =
    value >= 0.7
      ? "bg-green-500"
      : value >= 0.4
      ? "bg-yellow-500"
      : "bg-red-500";

  return (
    <div className="mb-3">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-400">{label}</span>
        <span className={colorClass}>{percentage}%</span>
      </div>
      <div className="w-full bg-gray-800 rounded-full h-1.5">
        <div
          className={`h-1.5 rounded-full ${barColor} transition-all duration-500`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

export default function EvaluationScore({ evaluation }: EvaluationScoreProps) {
  return (
    <div className="bg-[#1a1a1a] border border-gray-800 rounded-lg p-4">
      <h3 className="text-xs font-medium text-gray-400 uppercase mb-3">
        Evaluation
      </h3>
      <ScoreBar label="Composite" value={evaluation.composite_score} />
      <ScoreBar label="Grounding" value={evaluation.grounding_score} />
      <ScoreBar label="Coherence" value={evaluation.coherence_score} />
      <ScoreBar label="Hallucination" value={1 - evaluation.hallucination_penalty} />
    </div>
  );
}