/**
 * V10 · Sprint 3 · Data Query API hooks
 */
import { useQuery } from '@tanstack/react-query';
import { z } from 'zod';
import { apiClient } from '@/lib/api-client';

export const ScoreLineResponseSchema = z.object({
  province: z.string(),
  year: z.number().int(),
  scoreType: z.enum(['physics', 'history']),
  lines: z.array(
    z.object({
      batch: z.string(),
      score: z.number(),
      rank: z.number().int(),
    }),
  ),
});

export const RankEstimatorResponseSchema = z.object({
  province: z.string(),
  year: z.number().int(),
  scoreType: z.enum(['physics', 'history']),
  rank: z.number().int(),
  equivalentScore: z.number(),
});

export const MajorsResponseSchema = z.object({
  majors: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      category: z.string(),
    }),
  ),
  total: z.number().int(),
});

/**
 * D3-P3 · DataProvenance 契约（对应后端 admin/routes/sprint3_api.py DataProvenance）。
 * evidence_level 三级分级：official_release（官方发布）/ official_derived（官方数据推导）/
 * seed_estimated（未核验估算，必须展示警示）。
 */
export const DataProvenanceSchema = z.object({
  evidence_level: z.enum(['official_release', 'official_derived', 'seed_estimated']),
  publisher: z.string().nullish(),
  source_url: z.string().nullish(),
  fetched_at: z.string().nullish(),
  verified_by: z.string().nullish(),
  note: z.string().default(''),
});

export const MajorRankingResponseSchema = z.object({
  major_name: z.string(),
  year: z.number().int(),
  source: z.string(),
  ranking_system: z.string().default(''),
  discipline_code: z.string().nullish(),
  rankings: z.array(
    z.object({
      school: z.string(),
      rank: z.number().int(),
      prev_rank: z.number().int().nullish(),
      tier: z.string().default(''),
      score: z.number().nullish(),
      track: z.string().default(''),
      star: z.string().default(''),
      is_key_discipline: z.boolean().default(false),
      is_double_first_class: z.boolean().default(false),
    }),
  ),
  provenance: DataProvenanceSchema.nullish(),
  alternate_rankings: z
    .array(
      z.object({
        school: z.string(),
        rank: z.number().int(),
        prev_rank: z.number().int().nullish(),
        tier: z.string().default(''),
        score: z.number().nullish(),
        is_key_discipline: z.boolean().default(false),
        is_double_first_class: z.boolean().default(false),
        track: z.string().default(''),
        star: z.string().default(''),
      }),
    )
    .default([]),
  alternate_source: z.string().default(''),
});

/** 第五轮学科评估·单学科查询响应（对应后端 DisciplineEvalResponse）。 */
export const DisciplineEvalResponseSchema = z.object({
  discipline: z.string(),
  count: z.number().int(),
  schools: z.array(
    z.object({
      school: z.string(),
      grade_raw: z.string().default(''),
      grade_inferred: z.string().default(''),
      time: z.string().default(''),
      source: z.string().default(''),
      channel: z.string().default(''),
      url: z.string().default(''),
      archive: z.string().default(''),
      note: z.string().default(''),
    }),
  ),
  provenance: DataProvenanceSchema.nullish(),
});

export const MajorEmploymentResponseSchema = z.object({
  major_name: z.string(),
  year: z.number().int(),
  source: z.string(),
  metrics: z.object({
    employment_rate: z.number().nullish(),
    avg_salary: z.number().int().nullish(),
    salary_p25: z.number().int().nullish(),
    salary_p50: z.number().int().nullish(),
    salary_p75: z.number().int().nullish(),
    salary_p90: z.number().int().nullish(),
    unemployment_rate: z.number().nullish(),
    job_match_rate: z.number().nullish(),
    satisfaction: z.number().nullish(),
    further_study_rate: z.number().nullish(),
  }),
  top_industries: z.array(z.record(z.unknown())).default([]),
  top_employers: z.array(z.string()).default([]),
  top_cities: z.array(z.record(z.unknown())).default([]),
  career_paths: z.array(z.record(z.unknown())).default([]),
  provenance: DataProvenanceSchema.nullish(),
  official: z
    .object({
      employment_satisfaction: z
        .object({
          weighted_avg: z.number().nullish(),
          sample_count: z.number().int().nullish(),
          school_with_data: z.number().int().nullish(),
        })
        .nullish(),
      occupation_directions: z
        .array(z.object({ name: z.string(), ratio: z.string().nullish() }))
        .default([]),
      expected_directions: z
        .array(z.object({ name: z.string(), ratio: z.string().nullish() }))
        .default([]),
      entrepreneurship_industries: z.array(z.string()).default([]),
      postgraduate_majors: z
        .array(z.object({ code: z.string().nullish(), name: z.string().nullish() }))
        .default([]),
      direction_scope: z.string().default(''),
      school_count: z.number().int().default(0),
      rating: z
        .object({
          employment: z
            .object({
              score: z.number().nullish(),
              sample_count: z.number().int().nullish(),
            })
            .nullish(),
          overall: z
            .object({
              score: z.number().nullish(),
              sample_count: z.number().int().nullish(),
            })
            .nullish(),
          teaching_quality: z
            .object({
              score: z.number().nullish(),
              sample_count: z.number().int().nullish(),
            })
            .nullish(),
          school_condition: z
            .object({
              score: z.number().nullish(),
              sample_count: z.number().int().nullish(),
            })
            .nullish(),
          survey_year: z.number().int().nullish(),
          salary_index_scope: z.string().nullish(),
        })
        .nullish(),
      source: z.string().default(''),
      provenance: DataProvenanceSchema.nullish(),
    })
    .nullish(),
});

export type DataProvenance = z.infer<typeof DataProvenanceSchema>;
export type MajorRankingResponse = z.infer<typeof MajorRankingResponseSchema>;
export type MajorEmploymentResponse = z.infer<typeof MajorEmploymentResponseSchema>;

export const SchoolsResponseSchema = z.object({
  schools: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      province: z.string(),
      is985: z.boolean(),
      is211: z.boolean(),
    }),
  ),
  total: z.number().int(),
});

export type ScoreLineResponse = z.infer<typeof ScoreLineResponseSchema>;
export type RankEstimatorResponse = z.infer<typeof RankEstimatorResponseSchema>;
export type MajorsResponse = z.infer<typeof MajorsResponseSchema>;
export type SchoolsResponse = z.infer<typeof SchoolsResponseSchema>;
export type DisciplineEvalResponse = z.infer<typeof DisciplineEvalResponseSchema>;

export const dataQueryKeys = {
  all: ['data-query'] as const,
  scoreLine: (params: { province: string; year: number; scoreType: 'physics' | 'history' }) =>
    [...dataQueryKeys.all, 'score-line', params] as const,
  rankEstimator: (params: { province: string; year: number; scoreType: 'physics' | 'history'; rank: number }) =>
    [...dataQueryKeys.all, 'rank-estimator', params] as const,
  majors: (keyword?: string) => [...dataQueryKeys.all, 'majors', keyword ?? ''] as const,
  schools: (keyword?: string) => [...dataQueryKeys.all, 'schools', keyword ?? ''] as const,
  majorRankings: (code: string) => [...dataQueryKeys.all, 'major-rankings', code] as const,
  majorEmployment: (code: string) => [...dataQueryKeys.all, 'major-employment', code] as const,
  disciplines: () => [...dataQueryKeys.all, 'disciplines'] as const,
  disciplineEval: (discipline: string) => [...dataQueryKeys.all, 'discipline-eval', discipline] as const,
};

export function useScoreLineQuery(params: { province: string; year: number; scoreType: 'physics' | 'history' } | null) {
  return useQuery<ScoreLineResponse>({
    queryKey: params ? dataQueryKeys.scoreLine(params) : ['data-query', 'score-line', 'noop'],
    queryFn: () =>
      apiClient.get<ScoreLineResponse>(
        `/data-query/score-line?province=${encodeURIComponent(params!.province)}&year=${params!.year}&scoreType=${params!.scoreType}`,
        ScoreLineResponseSchema,
      ),
    enabled: Boolean(params),
    staleTime: 10 * 60 * 1000,
  });
}

export function useRankEstimatorQuery(
  params: { province: string; year: number; scoreType: 'physics' | 'history'; rank: number } | null,
) {
  return useQuery<RankEstimatorResponse>({
    queryKey: params ? dataQueryKeys.rankEstimator(params) : ['data-query', 'rank-estimator', 'noop'],
    queryFn: () =>
      apiClient.get<RankEstimatorResponse>(
        `/data-query/rank-estimator?province=${encodeURIComponent(params!.province)}&year=${params!.year}&scoreType=${params!.scoreType}&rank=${params!.rank}`,
        RankEstimatorResponseSchema,
      ),
    enabled: Boolean(params),
    select: (data) => ({
      ...data,
      equivalentScore: Math.round(data.equivalentScore),
    }),
  });
}

export function useMajorsQuery(keyword?: string) {
  return useQuery<MajorsResponse>({
    queryKey: dataQueryKeys.majors(keyword),
    queryFn: () => {
      const q = keyword ? `?keyword=${encodeURIComponent(keyword)}` : '';
      return apiClient.get<MajorsResponse>(`/data-query/majors${q}`, MajorsResponseSchema);
    },
    staleTime: 5 * 60 * 1000,
  });
}

export function useSchoolsQuery(keyword?: string) {
  return useQuery<SchoolsResponse>({
    queryKey: dataQueryKeys.schools(keyword),
    queryFn: () => {
      const q = keyword ? `?keyword=${encodeURIComponent(keyword)}` : '';
      return apiClient.get<SchoolsResponse>(`/data-query/schools${q}`, SchoolsResponseSchema);
    },
    staleTime: 5 * 60 * 1000,
  });
}

/** D3-P3 · 专业学科排名（软科 BCSR / 教育部学科评估）。 */
export function useMajorRankingsQuery(majorCode: string | null) {
  return useQuery<MajorRankingResponse>({
    queryKey: majorCode ? dataQueryKeys.majorRankings(majorCode) : ['data-query', 'major-rankings', 'noop'],
    queryFn: () =>
      apiClient.get<MajorRankingResponse>(
        `/data-query/majors/${encodeURIComponent(majorCode!)}/rankings`,
        MajorRankingResponseSchema,
      ),
    enabled: Boolean(majorCode),
    staleTime: 30 * 60 * 1000,
  });
}

/** D3-P3 · 专业就业数据（麦可思 / 估算）。 */
export function useMajorEmploymentQuery(majorCode: string | null) {
  return useQuery<MajorEmploymentResponse>({
    queryKey: majorCode ? dataQueryKeys.majorEmployment(majorCode) : ['data-query', 'major-employment', 'noop'],
    queryFn: () =>
      apiClient.get<MajorEmploymentResponse>(
        `/data-query/majors/${encodeURIComponent(majorCode!)}/employment`,
        MajorEmploymentResponseSchema,
      ),
    enabled: Boolean(majorCode),
    staleTime: 30 * 60 * 1000,
  });
}

/** 第五轮学科评估 · 学科列表（供下拉）。数据为各校官宣汇总，非官方完整榜单。 */
export function useDisciplinesQuery() {
  return useQuery<string[]>({
    queryKey: dataQueryKeys.disciplines(),
    queryFn: () => apiClient.get<string[]>('/data-query/disciplines', z.array(z.string())),
    staleTime: 60 * 60 * 1000,
  });
}

/** 第五轮学科评估 · 单学科各校等级（官宣汇总，带逐条出处）。 */
export function useDisciplineEvalQuery(discipline: string | null) {
  return useQuery<DisciplineEvalResponse>({
    queryKey: discipline ? dataQueryKeys.disciplineEval(discipline) : ['data-query', 'discipline-eval', 'noop'],
    queryFn: () =>
      apiClient.get<DisciplineEvalResponse>(
        `/data-query/disciplines/${encodeURIComponent(discipline!)}/evaluation`,
        DisciplineEvalResponseSchema,
      ),
    enabled: Boolean(discipline),
    staleTime: 30 * 60 * 1000,
  });
}