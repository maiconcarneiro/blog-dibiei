/*
 Script......: dif_awr.sql
 Description.: Compares in AWR the best avg elapsed time per execution of each SQL ID and plan hash value since
               a date against the history before it, for SQLs with 1000+ executions. STATUS shows Novo (no history),
               Melhor (better) or Pior (worse), and X_MELHOR shows how many times better or worse.
 Syntax......: @dif_awr <DATE>
 Parameters..: DATE       - reference date in the format yyyy-mm-dd
 Example.....: @dif_awr 2024-10-01
 Author......: Maicon Carneiro (dibiei.blog)
*/

  set pagesize 5000
  col x_melhor format 999999999.99
  set linesize 400
  with atual as (
     select sql_id,
               phv ,
               sum(executions) as executions,
               min(exe_avg) min_exe_avg
        from (
        select ss.sql_id, ss.plan_hash_value phv,
               sum(ss.executions_delta) executions,
                (sum(ss.elapsed_time_delta)/1000000)/sum(ss.executions_delta) exe_avg
            from dba_hist_sqlstat ss, dba_hist_snapshot s
        where ss.dbid = s.dbid
            and ss.instance_number = s.instance_number
            and ss.snap_id = s.snap_id
            and ss.executions_delta > 0
            and s.END_INTERVAL_TIME >= to_date('&1 00:00:00','yyyy-mm-dd hh24:mi:ss')
        group by ss.sql_id, ss.plan_hash_value
        )
        group by sql_id, phv
  )
  select a.sql_id,
         a.phv,
         a.executions,
         a.min_exe_avg as avg_secs_atual,
         h.min_exe_avg as avg_secs_hist,
         (case when a.min_exe_avg >= h.min_exe_avg
               then a.min_exe_avg / nullif(h.min_exe_avg,0)
               else h.min_exe_avg / nullif(a.min_exe_avg,0)
          end) x_melhor,
         (case when h.min_exe_avg is null then 'Novo' 
               when a.min_exe_avg <= h.min_exe_avg then 'Melhor' else 'Pior' 
          end) as status
  from atual a
  left join (
        select sql_id,
               phv ,
               sum(executions) executions,
               min(exe_avg) min_exe_avg
        from (
        select ss.sql_id, ss.plan_hash_value phv,
               sum(ss.executions_delta) executions,
                (sum(ss.elapsed_time_delta)/1000000)/sum(ss.executions_delta) exe_avg
            from dba_hist_sqlstat ss, dba_hist_snapshot s
        where ss.dbid = s.dbid
            and ss.instance_number = s.instance_number
            and ss.snap_id = s.snap_id
            and ss.executions_delta > 0
            and s.END_INTERVAL_TIME < to_date('&1 00:00:00','yyyy-mm-dd hh24:mi:ss')
        group by ss.sql_id, ss.plan_hash_value)
        group by sql_id, phv
     ) h on a.sql_id = h.sql_id and a.phv = h.phv
    where a.executions >=1000
  order by status, x_melhor desc;
