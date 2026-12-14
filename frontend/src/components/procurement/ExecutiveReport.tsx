import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { normalizeAnalysis, permitWarnings } from './evidence';

interface ExecutiveReportProps {
  onNavigate: (view: string) => void;
  analysisData?: any;
}

export default function ExecutiveReport({ onNavigate, analysisData }: ExecutiveReportProps) {
  const data = normalizeAnalysis(analysisData);
  const offers = data.analysis_data;
  const best = offers.find((offer: any) => offer.recommendation === 'Best Offer');
  const unresolved = offers.some((offer: any) => permitWarnings(offer).length > 0);
  return <div className="min-w-0 p-6 space-y-6">
    {/* Header */}
    <div className="flex items-center justify-between">
      <h1 className="text-2xl font-semibold">Executive Report</h1>
      <Button variant="outline" onClick={() => onNavigate('analysis')}>Back to Analysis</Button>
    </div>
    {/* Executive Summary */}
    <Card>
      <CardHeader><CardTitle>Executive Summary</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {!offers.length ? <p>No offer analysis available. Import evidence against a bidder in Analysis Results.</p> : <>
          <p>{offers.length} supplier offers analyzed. {best ? `${best.supplier_name} is the highest recommended offer in the current analysis.` : 'No preferred offer identified.'}</p>
          <p>{unresolved ? 'Recommendation remains provisional. Resolve licence evidence before award. Missing records alone neither approve nor disqualify a bidder.' : 'Review supplier documentation before award. Ranking does not establish regulatory compliance.'}</p>
          {offers.map((offer: any, index: number) => <div key={index}>
            {permitWarnings(offer).map(warning => <p key={warning} role="alert" className="p-3 bg-orange-50 text-orange-900">{offer.supplier_name}: {warning}</p>)}
          </div>)}
        </>}
      </CardContent>
    </Card>
    {/* Supplier Comparison Table */}
    <Card>
      <CardHeader><CardTitle>Supplier Comparison Summary</CardTitle></CardHeader>
      <CardContent className="space-y-4">
        {offers.map((offer: any, index: number) => <div key={index} className="border rounded-lg p-4 space-y-2">
          <h2 className="font-semibold">{offer.supplier_name}: {offer.offer_name}</h2>
          <p>{offer.recommendation || 'Unranked'}; Score: {offer.total_weighted_score ?? 'N/A'}</p>
          <p>Total price: {offer.summary_metrics?.['Total Price'] || 'N/A'}; Lead time: {offer.summary_metrics?.['Lead Time'] || 'N/A'}</p>
          <p>Licence evidence: {permitWarnings(offer).length ? 'Unverified; review required' : 'Not assessed in this report'}</p>
        </div>)}
      </CardContent>
    </Card>
    {/* Action Items */}
    <Card>
      <CardHeader><CardTitle>Action Items &amp; Next Steps</CardTitle></CardHeader>
      <CardContent><p>Confirm company identity, obtain claimed permits, and verify scope and current validity before award.</p></CardContent>
    </Card>
  </div>;
}
