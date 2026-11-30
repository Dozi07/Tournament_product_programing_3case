import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type { AnomaliesFilters, CorrectionCommand, DealsFilters, RunsFilters } from './contracts'

export const queryKeys = {
  runs: (filters?: RunsFilters) => ['runs', filters] as const,
  run: (runId: string) => ['run', runId] as const,
  deals: (runId: string, filters?: DealsFilters) => ['deals', runId, filters] as const,
  deal: (runId: string, dealId: string) => ['deal', runId, dealId] as const,
  lineage: (runId: string, dealId: string) => ['lineage', runId, dealId] as const,
  anomalies: (runId: string, filters?: AnomaliesFilters) => ['anomalies', runId, filters] as const,
  anomaly: (runId: string, anomalyId: string) => ['anomaly', runId, anomalyId] as const,
  report: (runId: string) => ['report', runId] as const,
}

export function useRuns(filters: RunsFilters) {
  return useQuery({ queryKey: queryKeys.runs(filters), queryFn: () => api.getRuns(filters) })
}

export function useRun(runId: string) {
  return useQuery({
    queryKey: queryKeys.run(runId),
    queryFn: () => api.getRun(runId),
    enabled: Boolean(runId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'queued' || status === 'processing' ? 2500 : false
    },
  })
}

export function useDeals(runId: string, filters: DealsFilters) {
  return useQuery({
    queryKey: queryKeys.deals(runId, filters),
    queryFn: () => api.getDeals(runId, filters),
    enabled: Boolean(runId),
    placeholderData: (previous) => previous,
  })
}

export function useAnomalies(runId: string, filters: AnomaliesFilters) {
  return useQuery({
    queryKey: queryKeys.anomalies(runId, filters),
    queryFn: () => api.getAnomalies(runId, filters),
    enabled: Boolean(runId),
    placeholderData: (previous) => previous,
  })
}

export function useCorrection(runId: string, anomalyId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (command: CorrectionCommand) => api.correctAnomaly(runId, anomalyId, command),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ['run', runId] }),
        client.invalidateQueries({ queryKey: ['deals', runId] }),
        client.invalidateQueries({ queryKey: ['deal', runId] }),
        client.invalidateQueries({ queryKey: ['lineage', runId] }),
        client.invalidateQueries({ queryKey: ['anomalies', runId] }),
        client.invalidateQueries({ queryKey: ['anomaly', runId, anomalyId] }),
        client.invalidateQueries({ queryKey: ['report', runId] }),
      ])
    },
  })
}
