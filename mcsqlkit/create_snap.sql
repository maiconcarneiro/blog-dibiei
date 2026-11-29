/*
 Script......: create_snap.sql
 Description.: Creates a manual AWR snapshot (DBMS_WORKLOAD_REPOSITORY.CREATE_SNAPSHOT).
 Syntax......: @create_snap
 Parameters..: none
 Example.....: @create_snap
 Author......: Maicon Carneiro (dibiei.blog)
*/

EXEC DBMS_WORKLOAD_REPOSITORY.create_snapshot;