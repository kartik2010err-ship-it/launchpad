"""Baseline: the schema exactly as production ran it before Alembic.

A database created before migrations existed is stamped at this revision
instead of being rebuilt (see app/db/bootstrap.py).

Revision ID: 0001
Revises: 
Created: 2026-12-28 18:33:43.260330
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('app_state',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('value', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('historical_projects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=60), nullable=False),
    sa.Column('source_project_id', sa.String(length=120), nullable=False),
    sa.Column('source_url', sa.Text(), nullable=True),
    sa.Column('permission_note', sa.Text(), nullable=True),
    sa.Column('title', sa.String(length=400), nullable=False),
    sa.Column('year', sa.Integer(), nullable=True),
    sa.Column('category', sa.String(length=160), nullable=True),
    sa.Column('subcategory', sa.String(length=160), nullable=True),
    sa.Column('project_type', sa.String(length=40), nullable=True),
    sa.Column('team_project', sa.Boolean(), nullable=True),
    sa.Column('abstract', sa.Text(), nullable=True),
    sa.Column('awards', sa.Text(), nullable=True),
    sa.Column('student_display', sa.String(length=400), nullable=True),
    sa.Column('school_display', sa.String(length=400), nullable=True),
    sa.Column('country', sa.String(length=120), nullable=True),
    sa.Column('state', sa.String(length=120), nullable=True),
    sa.Column('raw_metadata', sa.JSON(), nullable=False),
    sa.Column('imported_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source', 'source_project_id', name='uq_historical_source_id')
    )
    with op.batch_alter_table('historical_projects', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_historical_projects_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_historical_projects_source'), ['source'], unique=False)
        batch_op.create_index(batch_op.f('ix_historical_projects_source_project_id'), ['source_project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_historical_projects_year'), ['year'], unique=False)

    op.create_table('rate_limit_hits',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('bucket', sa.String(length=200), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('rate_limit_hits', schema=None) as batch_op:
        batch_op.create_index('ix_rate_limit_hits_bucket_created', ['bucket', 'created_at'], unique=False)

    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('email', sa.String(length=200), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('school', sa.String(length=160), nullable=True),
    sa.Column('grade_level', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)

    op.create_table('winning_projects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source_key', sa.String(length=60), nullable=False),
    sa.Column('source_name', sa.String(length=200), nullable=False),
    sa.Column('source_url', sa.String(length=500), nullable=True),
    sa.Column('external_id', sa.String(length=120), nullable=False),
    sa.Column('retrieved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('license_note', sa.Text(), nullable=True),
    sa.Column('is_illustrative', sa.Boolean(), nullable=False),
    sa.Column('field_provenance', sa.JSON(), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=False),
    sa.Column('year', sa.Integer(), nullable=True),
    sa.Column('competition_name', sa.String(length=200), nullable=True),
    sa.Column('category', sa.String(length=60), nullable=False),
    sa.Column('project_type', sa.String(length=30), nullable=False),
    sa.Column('division', sa.String(length=60), nullable=True),
    sa.Column('is_team', sa.Boolean(), nullable=False),
    sa.Column('team_size', sa.Integer(), nullable=True),
    sa.Column('award_title', sa.String(length=200), nullable=True),
    sa.Column('abstract', sa.Text(), nullable=True),
    sa.Column('research_question', sa.Text(), nullable=True),
    sa.Column('problem_statement', sa.Text(), nullable=True),
    sa.Column('methodology', sa.Text(), nullable=True),
    sa.Column('variables', sa.JSON(), nullable=False),
    sa.Column('data_summary', sa.Text(), nullable=True),
    sa.Column('results_summary', sa.Text(), nullable=True),
    sa.Column('judging_commentary', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source_key', 'external_id', name='uq_winning_project_source_ref')
    )
    with op.batch_alter_table('winning_projects', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_winning_projects_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_winning_projects_competition_name'), ['competition_name'], unique=False)
        batch_op.create_index(batch_op.f('ix_winning_projects_is_illustrative'), ['is_illustrative'], unique=False)
        batch_op.create_index(batch_op.f('ix_winning_projects_is_team'), ['is_team'], unique=False)
        batch_op.create_index(batch_op.f('ix_winning_projects_source_key'), ['source_key'], unique=False)
        batch_op.create_index(batch_op.f('ix_winning_projects_year'), ['year'], unique=False)

    op.create_table('historical_project_analyses',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('historical_project_id', sa.Integer(), nullable=False),
    sa.Column('research_question', sa.Text(), nullable=True),
    sa.Column('why_it_matters', sa.Text(), nullable=True),
    sa.Column('methodology', sa.Text(), nullable=True),
    sa.Column('scientific_depth', sa.Text(), nullable=True),
    sa.Column('novelty', sa.Text(), nullable=True),
    sa.Column('evidence', sa.Text(), nullable=True),
    sa.Column('lessons_for_students', sa.JSON(), nullable=False),
    sa.Column('model', sa.String(length=60), nullable=False),
    sa.Column('generated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['historical_project_id'], ['historical_projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('historical_project_analyses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_historical_project_analyses_historical_project_id'), ['historical_project_id'], unique=True)

    op.create_table('historical_project_tags',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('historical_project_id', sa.Integer(), nullable=False),
    sa.Column('tag', sa.String(length=80), nullable=False),
    sa.Column('origin', sa.String(length=20), nullable=False),
    sa.ForeignKeyConstraint(['historical_project_id'], ['historical_projects.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('historical_project_id', 'tag', name='uq_historical_tag')
    )
    with op.batch_alter_table('historical_project_tags', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_historical_project_tags_historical_project_id'), ['historical_project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_historical_project_tags_tag'), ['tag'], unique=False)

    op.create_table('workspaces',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=160), nullable=False),
    sa.Column('organization_name', sa.String(length=200), nullable=True),
    sa.Column('workspace_type', sa.String(length=40), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('join_code', sa.String(length=40), nullable=False),
    sa.Column('default_project_visibility', sa.String(length=20), nullable=False),
    sa.Column('leads_can_assign_mentors', sa.Boolean(), nullable=False),
    sa.Column('members_can_create_teams', sa.Boolean(), nullable=False),
    sa.Column('is_personal', sa.Boolean(), nullable=False),
    sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('workspaces', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workspaces_join_code'), ['join_code'], unique=True)

    op.create_table('teams',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('join_code', sa.String(length=40), nullable=False),
    sa.Column('is_discoverable', sa.Boolean(), nullable=False),
    sa.Column('mentor_id', sa.Integer(), nullable=True),
    sa.Column('competition_key', sa.String(length=60), nullable=True),
    sa.Column('max_members_override', sa.Integer(), nullable=True),
    sa.Column('membership_locked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['mentor_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'name', name='uq_team_name_per_workspace')
    )
    with op.batch_alter_table('teams', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_teams_join_code'), ['join_code'], unique=True)
        batch_op.create_index(batch_op.f('ix_teams_mentor_id'), ['mentor_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_teams_workspace_id'), ['workspace_id'], unique=False)

    op.create_table('workspace_invitations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('token', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('accepted_by_id', sa.Integer(), nullable=True),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['accepted_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('workspace_invitations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workspace_invitations_email'), ['email'], unique=False)
        batch_op.create_index(batch_op.f('ix_workspace_invitations_token'), ['token'], unique=True)
        batch_op.create_index(batch_op.f('ix_workspace_invitations_workspace_id'), ['workspace_id'], unique=False)

    op.create_table('workspace_memberships',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'user_id', name='uq_membership')
    )
    with op.batch_alter_table('workspace_memberships', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workspace_memberships_user_id'), ['user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workspace_memberships_workspace_id'), ['workspace_id'], unique=False)

    op.create_table('projects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('owner_id', sa.Integer(), nullable=True),
    sa.Column('owner_team_id', sa.Integer(), nullable=True),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('mentor_id', sa.Integer(), nullable=True),
    sa.Column('visibility', sa.String(length=20), nullable=False),
    sa.Column('title', sa.String(length=240), nullable=False),
    sa.Column('topic', sa.Text(), nullable=True),
    sa.Column('grade_level', sa.Integer(), nullable=False),
    sa.Column('project_type', sa.String(length=20), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('background_knowledge', sa.Text(), nullable=True),
    sa.Column('current_question', sa.Text(), nullable=False),
    sa.Column('stage', sa.String(length=40), nullable=False),
    sa.Column('competition_key', sa.String(length=60), nullable=True),
    sa.Column('competition_name', sa.String(length=160), nullable=True),
    sa.Column('competition_date', sa.Date(), nullable=True),
    sa.Column('school_deadline', sa.Date(), nullable=True),
    sa.Column('hours_per_week', sa.Float(), nullable=True),
    sa.Column('trials_planned', sa.Integer(), nullable=True),
    sa.Column('minutes_per_trial', sa.Integer(), nullable=True),
    sa.Column('teammates', sa.Integer(), nullable=False),
    sa.Column('already_experimenting', sa.Boolean(), nullable=False),
    sa.Column('status', sa.String(length=30), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_activity_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('(owner_id IS NOT NULL AND owner_team_id IS NULL) OR (owner_id IS NULL AND owner_team_id IS NOT NULL)', name='ck_project_single_owner'),
    sa.ForeignKeyConstraint(['mentor_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['owner_team_id'], ['teams.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_projects_mentor_id'), ['mentor_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_projects_owner_id'), ['owner_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_projects_owner_team_id'), ['owner_team_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_projects_workspace_id'), ['workspace_id'], unique=False)

    op.create_table('team_memberships',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('team_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('joined_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('team_id', 'user_id', name='uq_team_membership')
    )
    with op.batch_alter_table('team_memberships', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_team_memberships_team_id'), ['team_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_team_memberships_user_id'), ['user_id'], unique=False)

    op.create_table('ai_conversations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('shared_with_team', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('ai_conversations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ai_conversations_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_ai_conversations_user_id'), ['user_id'], unique=False)

    op.create_table('evaluations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('provider', sa.String(length=40), nullable=False),
    sa.Column('question_snapshot', sa.Text(), nullable=False),
    sa.Column('overall_score', sa.Integer(), nullable=False),
    sa.Column('information_completeness', sa.Integer(), nullable=False),
    sa.Column('dimensions', sa.JSON(), nullable=False),
    sa.Column('rubric', sa.JSON(), nullable=False),
    sa.Column('novelty', sa.JSON(), nullable=False),
    sa.Column('safety', sa.JSON(), nullable=False),
    sa.Column('signals', sa.JSON(), nullable=False),
    sa.Column('mentor_summary', sa.Text(), nullable=False),
    sa.Column('next_actions', sa.JSON(), nullable=False),
    sa.Column('socratic_questions', sa.JSON(), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('evaluations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_evaluations_project_id'), ['project_id'], unique=False)

    op.create_table('interview_turns',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('question_key', sa.String(length=60), nullable=False),
    sa.Column('question_text', sa.Text(), nullable=False),
    sa.Column('dimension', sa.String(length=40), nullable=False),
    sa.Column('why_asked', sa.Text(), nullable=True),
    sa.Column('answer_text', sa.Text(), nullable=True),
    sa.Column('followup_note', sa.Text(), nullable=True),
    sa.Column('asked_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('answered_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('interview_turns', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_interview_turns_project_id'), ['project_id'], unique=False)

    op.create_table('mentor_comments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('author_id', sa.Integer(), nullable=True),
    sa.Column('author_name', sa.String(length=120), nullable=False),
    sa.Column('author_role', sa.String(length=20), nullable=False),
    sa.Column('section', sa.String(length=60), nullable=False),
    sa.Column('comment_type', sa.String(length=20), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('requires_action', sa.Boolean(), nullable=False),
    sa.Column('resolved', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['author_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('mentor_comments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_mentor_comments_project_id'), ['project_id'], unique=False)

    op.create_table('mock_judge_sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('transcript', sa.JSON(), nullable=False),
    sa.Column('report', sa.JSON(), nullable=True),
    sa.Column('finished', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('mock_judge_sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_mock_judge_sessions_project_id'), ['project_id'], unique=False)

    op.create_table('notebook_entries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('entry_date', sa.Date(), nullable=False),
    sa.Column('what_was_done', sa.Text(), nullable=False),
    sa.Column('procedure_changes', sa.Text(), nullable=True),
    sa.Column('observations', sa.Text(), nullable=True),
    sa.Column('problems', sa.Text(), nullable=True),
    sa.Column('raw_measurements', sa.Text(), nullable=True),
    sa.Column('open_questions', sa.Text(), nullable=True),
    sa.Column('next_steps', sa.Text(), nullable=True),
    sa.Column('attachments', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('notebook_entries', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_notebook_entries_project_id'), ['project_id'], unique=False)

    op.create_table('outreach_contacts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('researcher_name', sa.String(length=160), nullable=False),
    sa.Column('institution', sa.String(length=200), nullable=True),
    sa.Column('email', sa.String(length=200), nullable=True),
    sa.Column('their_work', sa.Text(), nullable=True),
    sa.Column('template_key', sa.String(length=60), nullable=True),
    sa.Column('subject', sa.String(length=300), nullable=True),
    sa.Column('body', sa.Text(), nullable=True),
    sa.Column('status', sa.String(length=30), nullable=False),
    sa.Column('sent_on', sa.Date(), nullable=True),
    sa.Column('follow_up_on', sa.Date(), nullable=True),
    sa.Column('follow_up_done', sa.Boolean(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('outreach_contacts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_outreach_contacts_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_outreach_contacts_user_id'), ['user_id'], unique=False)

    op.create_table('poster_drafts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('layout_key', sa.String(length=40), nullable=True),
    sa.Column('sections', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('poster_drafts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_poster_drafts_project_id'), ['project_id'], unique=False)

    op.create_table('project_activities',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('actor_name', sa.String(length=120), nullable=False),
    sa.Column('project_title', sa.String(length=240), nullable=True),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('action', sa.String(length=60), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('project_activities', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_project_activities_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_project_activities_kind'), ['kind'], unique=False)
        batch_op.create_index(batch_op.f('ix_project_activities_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_project_activities_workspace_id'), ['workspace_id'], unique=False)

    op.create_table('question_revisions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=30), nullable=False),
    sa.Column('variant', sa.String(length=30), nullable=True),
    sa.Column('rationale', sa.Text(), nullable=True),
    sa.Column('improvements', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('question_revisions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_question_revisions_project_id'), ['project_id'], unique=False)

    op.create_table('research_plans',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('content', sa.JSON(), nullable=False),
    sa.Column('provider', sa.String(length=40), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('research_plans', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_research_plans_project_id'), ['project_id'], unique=False)

    op.create_table('team_contributions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('team_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('task', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('contribution_date', sa.Date(), nullable=True),
    sa.Column('hours', sa.Float(), nullable=True),
    sa.Column('completed', sa.Boolean(), nullable=False),
    sa.Column('requested_by_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.ForeignKeyConstraint(['requested_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('team_contributions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_team_contributions_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_team_contributions_team_id'), ['team_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_team_contributions_user_id'), ['user_id'], unique=False)

    op.create_table('timeline_tasks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('phase', sa.String(length=50), nullable=False),
    sa.Column('phase_index', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=240), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('start_date', sa.Date(), nullable=True),
    sa.Column('due_date', sa.Date(), nullable=True),
    sa.Column('status', sa.String(length=30), nullable=False),
    sa.Column('priority', sa.String(length=20), nullable=False),
    sa.Column('estimated_hours', sa.Float(), nullable=False),
    sa.Column('depends_on', sa.JSON(), nullable=False),
    sa.Column('requirement_source', sa.String(length=50), nullable=False),
    sa.Column('ai_note', sa.Text(), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('timeline_tasks', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_timeline_tasks_project_id'), ['project_id'], unique=False)

    op.create_table('ai_messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Integer(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('guide_ids', sa.JSON(), nullable=False),
    sa.Column('follow_ups', sa.JSON(), nullable=False),
    sa.Column('provider', sa.String(length=40), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['conversation_id'], ['ai_conversations.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('ai_messages', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ai_messages_conversation_id'), ['conversation_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('ai_messages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ai_messages_conversation_id'))

    op.drop_table('ai_messages')
    with op.batch_alter_table('timeline_tasks', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_timeline_tasks_project_id'))

    op.drop_table('timeline_tasks')
    with op.batch_alter_table('team_contributions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_team_contributions_user_id'))
        batch_op.drop_index(batch_op.f('ix_team_contributions_team_id'))
        batch_op.drop_index(batch_op.f('ix_team_contributions_project_id'))

    op.drop_table('team_contributions')
    with op.batch_alter_table('research_plans', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_research_plans_project_id'))

    op.drop_table('research_plans')
    with op.batch_alter_table('question_revisions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_question_revisions_project_id'))

    op.drop_table('question_revisions')
    with op.batch_alter_table('project_activities', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_project_activities_workspace_id'))
        batch_op.drop_index(batch_op.f('ix_project_activities_project_id'))
        batch_op.drop_index(batch_op.f('ix_project_activities_kind'))
        batch_op.drop_index(batch_op.f('ix_project_activities_created_at'))

    op.drop_table('project_activities')
    with op.batch_alter_table('poster_drafts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_poster_drafts_project_id'))

    op.drop_table('poster_drafts')
    with op.batch_alter_table('outreach_contacts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_outreach_contacts_user_id'))
        batch_op.drop_index(batch_op.f('ix_outreach_contacts_project_id'))

    op.drop_table('outreach_contacts')
    with op.batch_alter_table('notebook_entries', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_notebook_entries_project_id'))

    op.drop_table('notebook_entries')
    with op.batch_alter_table('mock_judge_sessions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_mock_judge_sessions_project_id'))

    op.drop_table('mock_judge_sessions')
    with op.batch_alter_table('mentor_comments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_mentor_comments_project_id'))

    op.drop_table('mentor_comments')
    with op.batch_alter_table('interview_turns', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_interview_turns_project_id'))

    op.drop_table('interview_turns')
    with op.batch_alter_table('evaluations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_evaluations_project_id'))

    op.drop_table('evaluations')
    with op.batch_alter_table('ai_conversations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ai_conversations_user_id'))
        batch_op.drop_index(batch_op.f('ix_ai_conversations_project_id'))

    op.drop_table('ai_conversations')
    with op.batch_alter_table('team_memberships', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_team_memberships_user_id'))
        batch_op.drop_index(batch_op.f('ix_team_memberships_team_id'))

    op.drop_table('team_memberships')
    with op.batch_alter_table('projects', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_projects_workspace_id'))
        batch_op.drop_index(batch_op.f('ix_projects_owner_team_id'))
        batch_op.drop_index(batch_op.f('ix_projects_owner_id'))
        batch_op.drop_index(batch_op.f('ix_projects_mentor_id'))

    op.drop_table('projects')
    with op.batch_alter_table('workspace_memberships', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workspace_memberships_workspace_id'))
        batch_op.drop_index(batch_op.f('ix_workspace_memberships_user_id'))

    op.drop_table('workspace_memberships')
    with op.batch_alter_table('workspace_invitations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workspace_invitations_workspace_id'))
        batch_op.drop_index(batch_op.f('ix_workspace_invitations_token'))
        batch_op.drop_index(batch_op.f('ix_workspace_invitations_email'))

    op.drop_table('workspace_invitations')
    with op.batch_alter_table('teams', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_teams_workspace_id'))
        batch_op.drop_index(batch_op.f('ix_teams_mentor_id'))
        batch_op.drop_index(batch_op.f('ix_teams_join_code'))

    op.drop_table('teams')
    with op.batch_alter_table('workspaces', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workspaces_join_code'))

    op.drop_table('workspaces')
    with op.batch_alter_table('historical_project_tags', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_historical_project_tags_tag'))
        batch_op.drop_index(batch_op.f('ix_historical_project_tags_historical_project_id'))

    op.drop_table('historical_project_tags')
    with op.batch_alter_table('historical_project_analyses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_historical_project_analyses_historical_project_id'))

    op.drop_table('historical_project_analyses')
    with op.batch_alter_table('winning_projects', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_winning_projects_year'))
        batch_op.drop_index(batch_op.f('ix_winning_projects_source_key'))
        batch_op.drop_index(batch_op.f('ix_winning_projects_is_team'))
        batch_op.drop_index(batch_op.f('ix_winning_projects_is_illustrative'))
        batch_op.drop_index(batch_op.f('ix_winning_projects_competition_name'))
        batch_op.drop_index(batch_op.f('ix_winning_projects_category'))

    op.drop_table('winning_projects')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_users_email'))

    op.drop_table('users')
    with op.batch_alter_table('rate_limit_hits', schema=None) as batch_op:
        batch_op.drop_index('ix_rate_limit_hits_bucket_created')

    op.drop_table('rate_limit_hits')
    with op.batch_alter_table('historical_projects', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_historical_projects_year'))
        batch_op.drop_index(batch_op.f('ix_historical_projects_source_project_id'))
        batch_op.drop_index(batch_op.f('ix_historical_projects_source'))
        batch_op.drop_index(batch_op.f('ix_historical_projects_category'))

    op.drop_table('historical_projects')
    op.drop_table('app_state')
