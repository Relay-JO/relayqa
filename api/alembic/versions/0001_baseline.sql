-- The schema of a new install: every table, constraint, index, function, trigger and lookup row, and no person.
-- Taken with pg_dump 18 (--no-owner --no-privileges --column-inserts) from a database the private history's
-- 83 migrations built, the two people that history seeded and the values no 1.0.0 database holds left out.
-- Run by 0001_baseline.py in the migration's own transaction.

--
-- Name: forbid_change(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.forbid_change() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
        END $$;


--
-- Name: security_events_guard(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.security_events_guard() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
        BEGIN
            IF TG_OP = 'UPDATE' OR OLD.at >= now() - interval '90 days' THEN
                RAISE EXCEPTION 'security_events is append-only, and keeps a row for 90 days'
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN OLD;
        END $$;


--
-- Name: accounts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.accounts (
    id integer NOT NULL,
    person_id integer NOT NULL,
    email character varying(254) NOT NULL,
    password_hash character varying(200) NOT NULL,
    lang character varying(2) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    suspended_at timestamp with time zone,
    last_project_id integer,
    stall_days smallint DEFAULT '7'::smallint NOT NULL,
    time_zone character varying(64) DEFAULT 'UTC'::character varying NOT NULL,
    time_zone_picked boolean DEFAULT false NOT NULL,
    notify_every smallint DEFAULT '15'::smallint,
    notified_at timestamp with time zone,
    email_off_token character varying(43) NOT NULL,
    last_sign_in_at timestamp with time zone,
    last_active_at timestamp with time zone,
    CONSTRAINT ck_accounts_email_lower CHECK (((email)::text = lower((email)::text))),
    CONSTRAINT ck_accounts_lang CHECK ((lang IN ('en', 'ar'))),
    CONSTRAINT ck_accounts_notify_every CHECK (((notify_every IS NULL) OR (notify_every = ANY (ARRAY[15, 30, 60, 360, 720])))),
    CONSTRAINT ck_accounts_stall_days CHECK (((stall_days >= 1) AND (stall_days <= 30)))
);


--
-- Name: accounts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.accounts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: accounts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.accounts_id_seq OWNED BY public.accounts.id;


--
-- Name: agent_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.agent_tokens (
    id integer NOT NULL,
    agent_id integer NOT NULL,
    token_hash character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    last_used_at timestamp with time zone,
    ending character varying(4)
);


--
-- Name: agent_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.agent_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: agent_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.agent_tokens_id_seq OWNED BY public.agent_tokens.id;


--
-- Name: attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.attachments (
    id integer NOT NULL,
    stored_name character varying(80) NOT NULL,
    original_name character varying(200),
    mime_type character varying(40) NOT NULL,
    size_bytes integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.attachments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.attachments_id_seq OWNED BY public.attachments.id;


--
-- Name: change_reasons; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.change_reasons (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: check_event_languages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_event_languages (
    id integer NOT NULL,
    check_event_id integer NOT NULL,
    product_language_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: check_event_languages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.check_event_languages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: check_event_languages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.check_event_languages_id_seq OWNED BY public.check_event_languages.id;


--
-- Name: check_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_events (
    id integer NOT NULL,
    check_id integer NOT NULL,
    kind character varying(20) NOT NULL,
    is_active boolean NOT NULL,
    languages character varying(10) NOT NULL,
    done_by integer,
    at timestamp with time zone NOT NULL,
    project_id integer NOT NULL,
    CONSTRAINT ck_check_events_done_by CHECK ((done_by IS NOT NULL)),
    CONSTRAINT ck_check_events_languages CHECK ((languages IN ('none', 'all', 'some')))
);


--
-- Name: check_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.check_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: check_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.check_events_id_seq OWNED BY public.check_events.id;


--
-- Name: check_languages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_languages (
    id integer NOT NULL,
    check_id integer NOT NULL,
    product_language_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: check_languages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.check_languages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: check_languages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.check_languages_id_seq OWNED BY public.check_languages.id;


--
-- Name: check_patterns; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_patterns (
    id integer NOT NULL,
    check_id integer NOT NULL,
    environment_id integer,
    release_id integer,
    rank integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: check_patterns_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.check_patterns_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: check_patterns_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.check_patterns_id_seq OWNED BY public.check_patterns.id;


--
-- Name: check_states; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_states (
    round_id integer NOT NULL,
    check_id integer NOT NULL,
    node_id integer NOT NULL,
    counted boolean NOT NULL,
    result_id integer,
    outcome character varying(20),
    tested_at timestamp with time zone,
    steps_total integer NOT NULL,
    steps_recorded integer NOT NULL,
    partial boolean NOT NULL,
    walked boolean NOT NULL,
    finished boolean NOT NULL,
    project_id integer NOT NULL,
    languages character varying(10),
    product_language_ids integer[]
);


--
-- Name: check_types; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_types (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: check_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.check_versions (
    id integer NOT NULL,
    check_id integer NOT NULL,
    version integer NOT NULL,
    element character varying(160) NOT NULL,
    check_type character varying(20) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL,
    change_reason character varying(20),
    change_note character varying(500)
);


--
-- Name: check_versions_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.check_versions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: check_versions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.check_versions_id_seq OWNED BY public.check_versions.id;


--
-- Name: checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.checks (
    id integer NOT NULL,
    node_id integer NOT NULL,
    code character varying(20) NOT NULL,
    check_kind character varying(10) NOT NULL,
    current_version integer NOT NULL,
    related_ticket_id integer,
    sort_order integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL,
    languages character varying(10) NOT NULL,
    CONSTRAINT ck_checks_kind CHECK ((check_kind IN ('field', 'scenario'))),
    CONSTRAINT ck_checks_languages CHECK ((languages IN ('none', 'all', 'some')))
);


--
-- Name: checks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.checks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: checks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.checks_id_seq OWNED BY public.checks.id;


--
-- Name: close_reasons; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.close_reasons (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    tone character varying(10) NOT NULL,
    kinds character varying(60) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: draft_batches; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.draft_batches (
    id integer NOT NULL,
    project_id integer NOT NULL,
    agent_id integer NOT NULL,
    node_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: draft_batches_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.draft_batches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: draft_batches_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.draft_batches_id_seq OWNED BY public.draft_batches.id;


--
-- Name: draft_checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.draft_checks (
    id integer NOT NULL,
    project_id integer NOT NULL,
    batch_id integer NOT NULL,
    sort_order integer NOT NULL,
    check_kind character varying(10) NOT NULL,
    check_type character varying(20) NOT NULL,
    element character varying(160) NOT NULL,
    steps json NOT NULL,
    related_ticket_id integer,
    languages character varying(10) NOT NULL,
    product_language_ids json NOT NULL,
    created_at timestamp with time zone NOT NULL,
    CONSTRAINT ck_draft_checks_kind CHECK ((check_kind IN ('field', 'scenario'))),
    CONSTRAINT ck_draft_checks_languages CHECK ((languages IN ('none', 'all', 'some')))
);


--
-- Name: draft_checks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.draft_checks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: draft_checks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.draft_checks_id_seq OWNED BY public.draft_checks.id;


--
-- Name: email_confirmations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_confirmations (
    id integer NOT NULL,
    account_id integer NOT NULL,
    new_email character varying(254) NOT NULL,
    token_hash character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    confirmed_at timestamp with time zone,
    cancelled_at timestamp with time zone
);


--
-- Name: email_confirmations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.email_confirmations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: email_confirmations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.email_confirmations_id_seq OWNED BY public.email_confirmations.id;


--
-- Name: environments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.environments (
    id integer NOT NULL,
    name character varying(60) NOT NULL,
    is_active boolean NOT NULL,
    sort_order integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: environments_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.environments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: environments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.environments_id_seq OWNED BY public.environments.id;


--
-- Name: event_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.event_attachments (
    id integer NOT NULL,
    event_id integer NOT NULL,
    attachment_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: event_attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.event_attachments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: event_attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.event_attachments_id_seq OWNED BY public.event_attachments.id;


--
-- Name: invitations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.invitations (
    id integer NOT NULL,
    token_hash character varying(64),
    invited_id integer,
    roles character varying(60) NOT NULL,
    created_by integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    used_by integer,
    declined_at timestamp with time zone,
    cancelled_at timestamp with time zone,
    project_id integer NOT NULL,
    sent_to character varying(254),
    CONSTRAINT ck_invitations_account_or_link CHECK (((token_hash IS NULL) <> (invited_id IS NULL)))
);


--
-- Name: invitations_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.invitations_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: invitations_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.invitations_id_seq OWNED BY public.invitations.id;


--
-- Name: mail_servers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.mail_servers (
    id integer NOT NULL,
    tool_address character varying(200) NOT NULL,
    host character varying(200) NOT NULL,
    port integer NOT NULL,
    security character varying(10) NOT NULL,
    user_name character varying(200) NOT NULL,
    password character varying(200) NOT NULL,
    sender character varying(254) NOT NULL,
    is_on boolean NOT NULL,
    saved_at timestamp with time zone NOT NULL,
    test_at timestamp with time zone,
    test_to character varying(254),
    test_failure character varying(300),
    turned_off_at timestamp with time zone,
    removed_count integer NOT NULL,
    turned_on_at timestamp with time zone,
    CONSTRAINT ck_mail_servers_one_row CHECK ((id = 1)),
    CONSTRAINT ck_mail_servers_port CHECK (((port >= 1) AND (port <= 65535))),
    CONSTRAINT ck_mail_servers_security CHECK ((security IN ('starttls', 'ssl', 'none')))
);


--
-- Name: mail_servers_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.mail_servers_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: mail_servers_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.mail_servers_id_seq OWNED BY public.mail_servers.id;


--
-- Name: membership_roles; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.membership_roles (
    id integer NOT NULL,
    membership_id integer NOT NULL,
    role character varying(20) NOT NULL,
    project_id integer NOT NULL,
    CONSTRAINT ck_membership_roles_role CHECK ((role IN ('owner', 'tester', 'developer')))
);


--
-- Name: membership_roles_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.membership_roles_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: membership_roles_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.membership_roles_id_seq OWNED BY public.membership_roles.id;


--
-- Name: memberships; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.memberships (
    id integer NOT NULL,
    person_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    removed_at timestamp with time zone,
    project_id integer NOT NULL,
    away_since timestamp with time zone,
    away_set_by integer,
    last_opened_at timestamp with time zone
);


--
-- Name: memberships_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.memberships_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: memberships_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.memberships_id_seq OWNED BY public.memberships.id;


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    id integer NOT NULL,
    kind character varying(30) NOT NULL,
    person_id integer,
    to_address character varying(254) NOT NULL,
    subject character varying(300) NOT NULL,
    html text NOT NULL,
    plain text NOT NULL,
    unsubscribe character varying(500),
    created_at timestamp with time zone NOT NULL,
    next_try_at timestamp with time zone NOT NULL,
    attempts smallint NOT NULL,
    last_error character varying(300),
    failed_at timestamp with time zone,
    lines_from timestamp with time zone
);


--
-- Name: messages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.messages_id_seq OWNED BY public.messages.id;


--
-- Name: nodes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.nodes (
    id integer NOT NULL,
    parent_id integer,
    title character varying(120) NOT NULL,
    description text,
    code_prefix character varying(6),
    icon character varying(40),
    path character varying(200) NOT NULL,
    sort_order integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    updated_at timestamp with time zone,
    updated_by integer,
    project_id integer NOT NULL,
    CONSTRAINT ck_nodes_prefix_on_root_only CHECK ((((parent_id IS NULL) AND (code_prefix IS NOT NULL)) OR ((parent_id IS NOT NULL) AND (code_prefix IS NULL))))
);


--
-- Name: nodes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.nodes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: nodes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.nodes_id_seq OWNED BY public.nodes.id;


--
-- Name: notifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notifications (
    id integer NOT NULL,
    person_id integer NOT NULL,
    kind character varying(40) NOT NULL,
    project_id integer,
    done_by integer NOT NULL,
    subject_id integer,
    detail character varying(300),
    created_at timestamp with time zone NOT NULL,
    read_at timestamp with time zone
);


--
-- Name: notifications_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.notifications_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: notifications_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.notifications_id_seq OWNED BY public.notifications.id;


--
-- Name: owner_grants; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.owner_grants (
    id integer NOT NULL,
    person_id integer NOT NULL,
    granted_by integer NOT NULL,
    drop_mine boolean NOT NULL,
    by_admin boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    accepted_at timestamp with time zone,
    declined_at timestamp with time zone,
    cancelled_at timestamp with time zone,
    project_id integer NOT NULL
);


--
-- Name: owner_grants_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.owner_grants_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: owner_grants_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.owner_grants_id_seq OWNED BY public.owner_grants.id;


--
-- Name: people; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.people (
    id integer NOT NULL,
    key character varying(30) NOT NULL,
    name character varying(80) NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    kind character varying(10) NOT NULL,
    is_admin boolean NOT NULL,
    owner_id integer,
    retired_at timestamp with time zone,
    retired_seq smallint DEFAULT '0'::smallint NOT NULL,
    drafts_on boolean DEFAULT false NOT NULL,
    CONSTRAINT ck_people_admin_is_human CHECK (((NOT is_admin) OR ((kind)::text = 'human'::text))),
    CONSTRAINT ck_people_agent_has_owner CHECK ((((kind)::text = 'agent'::text) = (owner_id IS NOT NULL))),
    CONSTRAINT ck_people_drafts_on_is_agent CHECK (((NOT drafts_on) OR ((kind)::text = 'agent'::text))),
    CONSTRAINT ck_people_kind CHECK ((kind IN ('human', 'agent'))),
    CONSTRAINT ck_people_retired_is_agent CHECK (((retired_at IS NULL) OR ((kind)::text = 'agent'::text)))
);


--
-- Name: people_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.people_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: people_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.people_id_seq OWNED BY public.people.id;


--
-- Name: prerequisites; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.prerequisites (
    id integer NOT NULL,
    node_id integer,
    title text NOT NULL,
    location text,
    reason text,
    sort_order integer NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: prerequisites_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.prerequisites_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: prerequisites_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.prerequisites_id_seq OWNED BY public.prerequisites.id;


--
-- Name: priorities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.priorities (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    tone character varying(10) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: product_languages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.product_languages (
    id integer NOT NULL,
    name character varying(40) NOT NULL,
    is_active boolean NOT NULL,
    sort_order integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: product_languages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.product_languages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: product_languages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.product_languages_id_seq OWNED BY public.product_languages.id;


--
-- Name: project_counters; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.project_counters (
    scope character varying(40) NOT NULL,
    last_value integer NOT NULL,
    project_id integer NOT NULL,
    CONSTRAINT ck_project_counters_positive CHECK ((last_value >= 1))
);


--
-- Name: projects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.projects (
    id integer NOT NULL,
    slug character varying(40) NOT NULL,
    name character varying(120) NOT NULL,
    description text,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    repo_url character varying(300),
    fixer_does_not_judge boolean DEFAULT false NOT NULL
);


--
-- Name: projects_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.projects_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: projects_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.projects_id_seq OWNED BY public.projects.id;


--
-- Name: readiness_verdicts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.readiness_verdicts (
    id integer NOT NULL,
    release_id integer NOT NULL,
    verdict character varying(10) NOT NULL,
    reason text,
    given_at timestamp with time zone NOT NULL,
    given_by integer NOT NULL,
    project_id integer NOT NULL,
    CONSTRAINT ck_readiness_verdicts_reason CHECK ((((verdict)::text = 'ready'::text) OR (reason IS NOT NULL))),
    CONSTRAINT ck_readiness_verdicts_verdict CHECK ((verdict IN ('ready', 'not_ready')))
);


--
-- Name: readiness_verdicts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.readiness_verdicts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: readiness_verdicts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.readiness_verdicts_id_seq OWNED BY public.readiness_verdicts.id;


--
-- Name: releases; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.releases (
    id integer NOT NULL,
    name character varying(40) NOT NULL,
    target_date date,
    status character varying(10) NOT NULL,
    released_at timestamp with time zone,
    released_by integer,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    project_id integer NOT NULL,
    CONSTRAINT ck_releases_released_at CHECK ((((status)::text = 'released'::text) = (released_at IS NOT NULL))),
    CONSTRAINT ck_releases_status CHECK ((status IN ('open', 'released')))
);


--
-- Name: releases_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.releases_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: releases_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.releases_id_seq OWNED BY public.releases.id;


--
-- Name: repeat_keys; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.repeat_keys (
    person_id integer NOT NULL,
    key character varying(64) NOT NULL,
    command character varying(40) NOT NULL,
    fingerprint character varying(64) NOT NULL,
    answer jsonb,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: reset_links; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.reset_links (
    id integer NOT NULL,
    account_id integer NOT NULL,
    token_hash character varying(64) NOT NULL,
    created_by integer,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone
);


--
-- Name: reset_links_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.reset_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: reset_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.reset_links_id_seq OWNED BY public.reset_links.id;


--
-- Name: reset_requests; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.reset_requests (
    id integer NOT NULL,
    account_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    closed_at timestamp with time zone
);


--
-- Name: reset_requests_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.reset_requests_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: reset_requests_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.reset_requests_id_seq OWNED BY public.reset_requests.id;


--
-- Name: result_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.result_attachments (
    id integer NOT NULL,
    result_id integer NOT NULL,
    attachment_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: result_attachments_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.result_attachments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: result_attachments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.result_attachments_id_seq OWNED BY public.result_attachments.id;


--
-- Name: result_values; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.result_values (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    tone character varying(10) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: results; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.results (
    id integer NOT NULL,
    round_id integer NOT NULL,
    check_id integer NOT NULL,
    check_version integer NOT NULL,
    result character varying(20) NOT NULL,
    severity character varying(20),
    note text,
    tested_at timestamp with time zone NOT NULL,
    tester_id integer NOT NULL,
    project_id integer NOT NULL,
    is_latest boolean NOT NULL,
    blocked_by_ticket_id integer,
    block_lifted_at timestamp with time zone,
    product_language_id integer,
    CONSTRAINT ck_results_fail_has_severity CHECK ((((result)::text <> 'fail'::text) OR (severity IS NOT NULL)))
);


--
-- Name: results_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.results_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: results_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.results_id_seq OWNED BY public.results.id;


--
-- Name: round_languages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_languages (
    id integer NOT NULL,
    round_id integer NOT NULL,
    product_language_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: round_languages_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_languages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_languages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_languages_id_seq OWNED BY public.round_languages.id;


--
-- Name: round_parts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_parts (
    id integer NOT NULL,
    round_id integer NOT NULL,
    node_id integer,
    check_id integer,
    holder_id integer,
    act character varying(12) NOT NULL,
    reason text,
    done_by integer NOT NULL,
    at timestamp with time zone NOT NULL,
    project_id integer NOT NULL,
    ends_part_id integer,
    kept_part_id integer,
    CONSTRAINT ck_round_parts_act CHECK ((act IN ('start', 'assign', 'take', 'give_back', 'left'))),
    CONSTRAINT ck_round_parts_ends CHECK (((ends_part_id IS NULL) OR ((node_id IS NULL) AND (check_id IS NULL) AND (holder_id IS NULL) AND (act IN ('give_back', 'left'))))),
    CONSTRAINT ck_round_parts_holder CHECK (((holder_id IS NULL) = (act IN ('give_back', 'left')))),
    CONSTRAINT ck_round_parts_kept CHECK (((kept_part_id IS NULL) OR (holder_id IS NOT NULL))),
    CONSTRAINT ck_round_parts_one_place CHECK (((node_id IS NULL) OR (check_id IS NULL))),
    CONSTRAINT ck_round_parts_reason CHECK ((((act)::text <> 'give_back'::text) OR (reason IS NOT NULL)))
);


--
-- Name: round_parts_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_parts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_parts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_parts_id_seq OWNED BY public.round_parts.id;


--
-- Name: round_prerequisites; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_prerequisites (
    id integer NOT NULL,
    round_id integer NOT NULL,
    prerequisite_id integer NOT NULL,
    is_ticked boolean NOT NULL,
    ticked_at timestamp with time zone NOT NULL,
    ticked_by integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: round_prerequisites_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_prerequisites_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_prerequisites_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_prerequisites_id_seq OWNED BY public.round_prerequisites.id;


--
-- Name: round_progress; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_progress (
    id integer NOT NULL,
    round_id integer NOT NULL,
    node_id integer NOT NULL,
    holder_id integer,
    part_id integer,
    total integer NOT NULL,
    tested integer NOT NULL,
    passed integer NOT NULL,
    failed integer NOT NULL,
    noted integer NOT NULL,
    na integer NOT NULL,
    unclear integer NOT NULL,
    blocked integer NOT NULL,
    partial integer NOT NULL,
    waiting integer NOT NULL,
    last_tested_at timestamp with time zone,
    project_id integer NOT NULL,
    since timestamp with time zone,
    acted_at timestamp with time zone,
    last_act_at timestamp with time zone,
    last_act_check_id integer,
    done_by_last_act_at timestamp with time zone
);


--
-- Name: round_progress_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_progress_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_progress_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_progress_id_seq OWNED BY public.round_progress.id;


--
-- Name: round_scope_checks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_scope_checks (
    id integer NOT NULL,
    round_id integer NOT NULL,
    check_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: round_scope_checks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_scope_checks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_scope_checks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_scope_checks_id_seq OWNED BY public.round_scope_checks.id;


--
-- Name: round_scope_nodes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_scope_nodes (
    id integer NOT NULL,
    round_id integer NOT NULL,
    node_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: round_scope_nodes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_scope_nodes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_scope_nodes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_scope_nodes_id_seq OWNED BY public.round_scope_nodes.id;


--
-- Name: round_views; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.round_views (
    id integer NOT NULL,
    person_id integer NOT NULL,
    round_id integer NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: round_views_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.round_views_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: round_views_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.round_views_id_seq OWNED BY public.round_views.id;


--
-- Name: rounds; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.rounds (
    id integer NOT NULL,
    number integer NOT NULL,
    status character varying(10) NOT NULL,
    build character varying(40),
    note text,
    started_by integer CONSTRAINT rounds_tester_id_not_null NOT NULL,
    started_at timestamp with time zone NOT NULL,
    closed_at timestamp with time zone,
    project_id integer NOT NULL,
    checks_total integer,
    name character varying(80),
    release_id integer,
    environment_id integer,
    scope character varying(10) NOT NULL,
    CONSTRAINT ck_rounds_scope CHECK ((scope IN ('tree', 'nodes', 'list'))),
    CONSTRAINT ck_rounds_status CHECK ((status IN ('running', 'closed')))
);


--
-- Name: rounds_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.rounds_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: rounds_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.rounds_id_seq OWNED BY public.rounds.id;


--
-- Name: security_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.security_events (
    id integer NOT NULL,
    at timestamp with time zone NOT NULL,
    event_type character varying(40) NOT NULL,
    done_by integer,
    subject_id integer,
    project_id integer,
    ip character varying(45),
    detail character varying(300)
);


--
-- Name: security_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.security_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: security_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.security_events_id_seq OWNED BY public.security_events.id;


--
-- Name: sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sessions (
    id character varying(64) NOT NULL,
    account_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    last_used_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone
);


--
-- Name: settings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.settings (
    key character varying(40) NOT NULL,
    value character varying(200) NOT NULL
);


--
-- Name: setup_codes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.setup_codes (
    id integer NOT NULL,
    code_hash character varying(64) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: setup_codes_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.setup_codes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: setup_codes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.setup_codes_id_seq OWNED BY public.setup_codes.id;


--
-- Name: severities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.severities (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    tone character varying(10) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: sign_in_locks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sign_in_locks (
    account_id integer NOT NULL,
    failed_count integer NOT NULL,
    locked_until timestamp with time zone
);


--
-- Name: sign_up_links; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sign_up_links (
    id integer NOT NULL,
    token_hash character varying(64) NOT NULL,
    created_by integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone,
    used_by integer,
    cancelled_at timestamp with time zone
);


--
-- Name: sign_up_links_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.sign_up_links_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: sign_up_links_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.sign_up_links_id_seq OWNED BY public.sign_up_links.id;


--
-- Name: step_results; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.step_results (
    id integer NOT NULL,
    result_id integer NOT NULL,
    step_no integer NOT NULL,
    result character varying(20) NOT NULL,
    note text,
    project_id integer NOT NULL
);


--
-- Name: step_results_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.step_results_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: step_results_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.step_results_id_seq OWNED BY public.step_results.id;


--
-- Name: steps; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.steps (
    id integer NOT NULL,
    check_version_id integer NOT NULL,
    step_no integer NOT NULL,
    action text NOT NULL,
    expected text NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: steps_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.steps_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: steps_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.steps_id_seq OWNED BY public.steps.id;


--
-- Name: ticket_followers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ticket_followers (
    ticket_id integer NOT NULL,
    person_id integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    project_id integer NOT NULL
);


--
-- Name: ticket_kinds; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ticket_kinds (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    prefix character varying(6) NOT NULL,
    tone character varying(10) NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: ticket_statuses; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ticket_statuses (
    code character varying(20) NOT NULL,
    label_ar character varying(40) NOT NULL,
    label_en character varying(40) NOT NULL,
    tone character varying(10) NOT NULL,
    is_open boolean NOT NULL,
    sort_order integer NOT NULL
);


--
-- Name: tickets; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.tickets (
    id integer NOT NULL,
    code character varying(20) NOT NULL,
    title character varying(200) NOT NULL,
    kind character varying(20) NOT NULL,
    priority character varying(20),
    node_id integer,
    check_id integer,
    opened_by_result_id integer,
    step_no integer,
    parent_ticket_id integer,
    status character varying(20) NOT NULL,
    severity character varying(20),
    resolution character varying(200),
    close_reason character varying(20),
    duplicate_of_id integer,
    closed_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    created_by integer NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    project_id integer NOT NULL,
    product_language_id integer,
    commit_ref character varying(200),
    steps_to_reproduce text,
    assignee_id integer,
    answer_assignee_id integer,
    return_release_id integer,
    return_date date,
    paused_at timestamp with time zone,
    paused_by integer,
    pause_reason text,
    pause_reached text,
    agent_read_at timestamp with time zone,
    joined_steps integer[] DEFAULT '{}'::integer[] NOT NULL,
    asked_ids integer[] DEFAULT '{}'::integer[] NOT NULL,
    ready_by_id integer,
    found_in_release_id integer,
    found_round_id integer,
    CONSTRAINT ck_tickets_found_round_whole CHECK (((opened_by_result_id IS NULL) = (found_round_id IS NULL))),
    CONSTRAINT ck_tickets_one_return_point CHECK (((return_release_id IS NULL) OR (return_date IS NULL))),
    CONSTRAINT ck_tickets_pause_in_progress CHECK (((paused_at IS NULL) OR ((status)::text = 'in_progress'::text))),
    CONSTRAINT ck_tickets_pause_whole CHECK ((((paused_at IS NULL) = (paused_by IS NULL)) AND ((paused_at IS NULL) = (pause_reason IS NULL)) AND ((paused_at IS NULL) = (pause_reached IS NULL))))
);


--
-- Name: tickets_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.tickets_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: tickets_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.tickets_id_seq OWNED BY public.tickets.id;


--
-- Name: timeline_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.timeline_events (
    id integer NOT NULL,
    ticket_id integer NOT NULL,
    done_by integer NOT NULL,
    event_type character varying(30) NOT NULL,
    from_status character varying(20),
    to_status character varying(20),
    body text,
    round_id integer,
    created_at timestamp with time zone NOT NULL,
    project_id integer NOT NULL,
    build character varying(40)
);


--
-- Name: timeline_events_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.timeline_events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: timeline_events_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.timeline_events_id_seq OWNED BY public.timeline_events.id;


--
-- Name: accounts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts ALTER COLUMN id SET DEFAULT nextval('public.accounts_id_seq'::regclass);


--
-- Name: agent_tokens id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_tokens ALTER COLUMN id SET DEFAULT nextval('public.agent_tokens_id_seq'::regclass);


--
-- Name: attachments id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments ALTER COLUMN id SET DEFAULT nextval('public.attachments_id_seq'::regclass);


--
-- Name: check_event_languages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages ALTER COLUMN id SET DEFAULT nextval('public.check_event_languages_id_seq'::regclass);


--
-- Name: check_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events ALTER COLUMN id SET DEFAULT nextval('public.check_events_id_seq'::regclass);


--
-- Name: check_languages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages ALTER COLUMN id SET DEFAULT nextval('public.check_languages_id_seq'::regclass);


--
-- Name: check_patterns id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns ALTER COLUMN id SET DEFAULT nextval('public.check_patterns_id_seq'::regclass);


--
-- Name: check_versions id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions ALTER COLUMN id SET DEFAULT nextval('public.check_versions_id_seq'::regclass);


--
-- Name: checks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks ALTER COLUMN id SET DEFAULT nextval('public.checks_id_seq'::regclass);


--
-- Name: draft_batches id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches ALTER COLUMN id SET DEFAULT nextval('public.draft_batches_id_seq'::regclass);


--
-- Name: draft_checks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks ALTER COLUMN id SET DEFAULT nextval('public.draft_checks_id_seq'::regclass);


--
-- Name: email_confirmations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_confirmations ALTER COLUMN id SET DEFAULT nextval('public.email_confirmations_id_seq'::regclass);


--
-- Name: environments id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.environments ALTER COLUMN id SET DEFAULT nextval('public.environments_id_seq'::regclass);


--
-- Name: event_attachments id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments ALTER COLUMN id SET DEFAULT nextval('public.event_attachments_id_seq'::regclass);


--
-- Name: invitations id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations ALTER COLUMN id SET DEFAULT nextval('public.invitations_id_seq'::regclass);


--
-- Name: mail_servers id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mail_servers ALTER COLUMN id SET DEFAULT nextval('public.mail_servers_id_seq'::regclass);


--
-- Name: membership_roles id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.membership_roles ALTER COLUMN id SET DEFAULT nextval('public.membership_roles_id_seq'::regclass);


--
-- Name: memberships id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships ALTER COLUMN id SET DEFAULT nextval('public.memberships_id_seq'::regclass);


--
-- Name: messages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages ALTER COLUMN id SET DEFAULT nextval('public.messages_id_seq'::regclass);


--
-- Name: nodes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes ALTER COLUMN id SET DEFAULT nextval('public.nodes_id_seq'::regclass);


--
-- Name: notifications id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications ALTER COLUMN id SET DEFAULT nextval('public.notifications_id_seq'::regclass);


--
-- Name: owner_grants id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.owner_grants ALTER COLUMN id SET DEFAULT nextval('public.owner_grants_id_seq'::regclass);


--
-- Name: people id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.people ALTER COLUMN id SET DEFAULT nextval('public.people_id_seq'::regclass);


--
-- Name: prerequisites id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites ALTER COLUMN id SET DEFAULT nextval('public.prerequisites_id_seq'::regclass);


--
-- Name: product_languages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_languages ALTER COLUMN id SET DEFAULT nextval('public.product_languages_id_seq'::regclass);


--
-- Name: projects id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.projects ALTER COLUMN id SET DEFAULT nextval('public.projects_id_seq'::regclass);


--
-- Name: readiness_verdicts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts ALTER COLUMN id SET DEFAULT nextval('public.readiness_verdicts_id_seq'::regclass);


--
-- Name: releases id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases ALTER COLUMN id SET DEFAULT nextval('public.releases_id_seq'::regclass);


--
-- Name: reset_links id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_links ALTER COLUMN id SET DEFAULT nextval('public.reset_links_id_seq'::regclass);


--
-- Name: reset_requests id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_requests ALTER COLUMN id SET DEFAULT nextval('public.reset_requests_id_seq'::regclass);


--
-- Name: result_attachments id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments ALTER COLUMN id SET DEFAULT nextval('public.result_attachments_id_seq'::regclass);


--
-- Name: results id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results ALTER COLUMN id SET DEFAULT nextval('public.results_id_seq'::regclass);


--
-- Name: round_languages id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages ALTER COLUMN id SET DEFAULT nextval('public.round_languages_id_seq'::regclass);


--
-- Name: round_parts id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts ALTER COLUMN id SET DEFAULT nextval('public.round_parts_id_seq'::regclass);


--
-- Name: round_prerequisites id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites ALTER COLUMN id SET DEFAULT nextval('public.round_prerequisites_id_seq'::regclass);


--
-- Name: round_progress id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress ALTER COLUMN id SET DEFAULT nextval('public.round_progress_id_seq'::regclass);


--
-- Name: round_scope_checks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks ALTER COLUMN id SET DEFAULT nextval('public.round_scope_checks_id_seq'::regclass);


--
-- Name: round_scope_nodes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes ALTER COLUMN id SET DEFAULT nextval('public.round_scope_nodes_id_seq'::regclass);


--
-- Name: round_views id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views ALTER COLUMN id SET DEFAULT nextval('public.round_views_id_seq'::regclass);


--
-- Name: rounds id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds ALTER COLUMN id SET DEFAULT nextval('public.rounds_id_seq'::regclass);


--
-- Name: security_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.security_events ALTER COLUMN id SET DEFAULT nextval('public.security_events_id_seq'::regclass);


--
-- Name: setup_codes id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.setup_codes ALTER COLUMN id SET DEFAULT nextval('public.setup_codes_id_seq'::regclass);


--
-- Name: sign_up_links id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_up_links ALTER COLUMN id SET DEFAULT nextval('public.sign_up_links_id_seq'::regclass);


--
-- Name: step_results id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results ALTER COLUMN id SET DEFAULT nextval('public.step_results_id_seq'::regclass);


--
-- Name: steps id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.steps ALTER COLUMN id SET DEFAULT nextval('public.steps_id_seq'::regclass);


--
-- Name: tickets id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets ALTER COLUMN id SET DEFAULT nextval('public.tickets_id_seq'::regclass);


--
-- Name: timeline_events id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events ALTER COLUMN id SET DEFAULT nextval('public.timeline_events_id_seq'::regclass);


--
-- Data for Name: accounts; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: agent_tokens; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: attachments; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: change_reasons; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('unclear', 'غير واضح للمختبِر', 'Unclear to the tester', 1);
INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('wrong_steps', 'خطوات خاطئة', 'Wrong steps', 2);
INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('screen_changed', 'الشاشة تغيّرت', 'The screen changed', 3);
INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('wording', 'تصحيح صياغة', 'Wording fix', 4);
INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('other', 'أخرى', 'Other', 6);
INSERT INTO public.change_reasons (code, label_ar, label_en, sort_order) VALUES ('wrong_type', 'تصحيح نوع الفحص', 'Wrong check type', 5);


--
-- Data for Name: check_event_languages; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: check_events; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: check_languages; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: check_patterns; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: check_states; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: check_types; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('display', 'عرض', 'Display', 1);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('required', 'إلزامي', 'Required', 2);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('input', 'إدخال', 'Input', 3);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('boundary', 'حدود', 'Boundary', 4);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('calculation', 'حساب', 'Calculation', 5);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('behavior', 'سلوك', 'Behavior', 6);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('effect', 'أثر', 'Effect', 7);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('protection', 'حماية', 'Protection', 8);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('permission', 'صلاحية', 'Permission', 9);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('language', 'لغة', 'Language', 10);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('exploratory', 'استكشاف', 'Exploratory', 11);
INSERT INTO public.check_types (code, label_ar, label_en, sort_order) VALUES ('scenario', 'سيناريو', 'Scenario', 12);


--
-- Data for Name: check_versions; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: checks; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: close_reasons; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('by_design', 'سلوك مقصود', 'By design', 'grey', 'bug', 2);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('cannot_reproduce', 'لا يتكرر', 'Cannot reproduce', 'grey', 'bug', 3);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('wont_do', 'لن يُنفَّذ', 'Won''t do', 'grey', 'enhancement,feature', 5);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('wrong_kind', 'نوع خاطئ', 'Wrong kind', 'grey', 'bug,enhancement,feature', 6);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('duplicate', 'مكررة', 'Duplicate', 'grey', 'bug,enhancement,feature', 4);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('fixed', 'أُصلح', 'Fixed', 'green', 'bug', 1);
INSERT INTO public.close_reasons (code, label_ar, label_en, tone, kinds, sort_order) VALUES ('done', 'تم', 'Done', 'green', 'enhancement,feature', 1);


--
-- Data for Name: draft_batches; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: draft_checks; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: email_confirmations; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: environments; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: event_attachments; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: invitations; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: mail_servers; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: membership_roles; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: memberships; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: messages; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: nodes; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: owner_grants; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: people; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: prerequisites; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: priorities; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.priorities (code, label_ar, label_en, tone, sort_order) VALUES ('urgent', 'عاجل', 'Urgent', 'red', 1);
INSERT INTO public.priorities (code, label_ar, label_en, tone, sort_order) VALUES ('soon', 'قريب', 'Soon', 'amber', 2);
INSERT INTO public.priorities (code, label_ar, label_en, tone, sort_order) VALUES ('later', 'لاحقاً', 'Later', 'grey', 3);


--
-- Data for Name: product_languages; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: project_counters; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: projects; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: readiness_verdicts; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: releases; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: repeat_keys; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: reset_links; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: reset_requests; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: result_attachments; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: result_values; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('pass', 'نجح', 'Pass', 'green', 1);
INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('fail', 'فشل', 'Fail', 'red', 2);
INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('note', 'ملاحظة', 'Note', 'amber', 3);
INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('na', 'لا ينطبق', 'N/A', 'grey', 4);
INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('unclear', 'غير واضح', 'Unclear', 'blue', 5);
INSERT INTO public.result_values (code, label_ar, label_en, tone, sort_order) VALUES ('blocked', 'محجوب', 'Blocked', 'olive', 6);


--
-- Data for Name: results; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_languages; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_parts; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_prerequisites; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_progress; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_scope_checks; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_scope_nodes; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: round_views; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: rounds; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: security_events; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: sessions; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: settings; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.settings (key, value) VALUES ('open_sign_up', 'off');


--
-- Data for Name: setup_codes; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: severities; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.severities (code, label_ar, label_en, tone, sort_order) VALUES ('blocker', 'يوقف العمل', 'Blocker', 'red', 1);
INSERT INTO public.severities (code, label_ar, label_en, tone, sort_order) VALUES ('major', 'مهم', 'Major', 'amber', 2);
INSERT INTO public.severities (code, label_ar, label_en, tone, sort_order) VALUES ('minor', 'شكلي', 'Minor', 'grey', 3);


--
-- Data for Name: sign_in_locks; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: sign_up_links; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: step_results; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: steps; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: ticket_followers; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: ticket_kinds; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.ticket_kinds (code, label_ar, label_en, prefix, tone, sort_order) VALUES ('bug', 'خلل', 'Bug', 'BUG', 'red', 1);
INSERT INTO public.ticket_kinds (code, label_ar, label_en, prefix, tone, sort_order) VALUES ('feature', 'ميزة', 'Feature', 'FEA', 'olive', 3);
INSERT INTO public.ticket_kinds (code, label_ar, label_en, prefix, tone, sort_order) VALUES ('enhancement', 'تحسين', 'Enhancement', 'ENH', 'blue', 2);


--
-- Data for Name: ticket_statuses; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('needs_info', 'بحاجة لمعلومة منك', 'Needs your info', 'blue', true, 2);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('in_progress', 'قيد العمل', 'In progress', 'amber', true, 3);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('awaiting_retest', 'بانتظار إعادة فحصك', 'Awaiting your retest', 'olive', true, 4);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('new', 'جديدة', 'New', 'grey', true, 1);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('closed', 'مغلقة', 'Closed', 'green', false, 5);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('reopened', 'أُعيد فتحها', 'Reopened', 'red', true, 6);
INSERT INTO public.ticket_statuses (code, label_ar, label_en, tone, is_open, sort_order) VALUES ('deferred', 'مؤجَّلة', 'Deferred', 'grey', false, 7);


--
-- Data for Name: tickets; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Data for Name: timeline_events; Type: TABLE DATA; Schema: public; Owner: -
--


--
-- Name: accounts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.accounts_id_seq', 1, false);


--
-- Name: agent_tokens_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.agent_tokens_id_seq', 1, false);


--
-- Name: attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.attachments_id_seq', 1, false);


--
-- Name: check_event_languages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.check_event_languages_id_seq', 1, false);


--
-- Name: check_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.check_events_id_seq', 1, false);


--
-- Name: check_languages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.check_languages_id_seq', 1, false);


--
-- Name: check_patterns_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.check_patterns_id_seq', 1, false);


--
-- Name: check_versions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.check_versions_id_seq', 1, false);


--
-- Name: checks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.checks_id_seq', 1, false);


--
-- Name: draft_batches_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.draft_batches_id_seq', 1, false);


--
-- Name: draft_checks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.draft_checks_id_seq', 1, false);


--
-- Name: email_confirmations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.email_confirmations_id_seq', 1, false);


--
-- Name: environments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.environments_id_seq', 1, false);


--
-- Name: event_attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.event_attachments_id_seq', 1, false);


--
-- Name: invitations_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.invitations_id_seq', 1, false);


--
-- Name: mail_servers_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.mail_servers_id_seq', 1, false);


--
-- Name: membership_roles_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.membership_roles_id_seq', 1, false);


--
-- Name: memberships_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.memberships_id_seq', 1, false);


--
-- Name: messages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.messages_id_seq', 1, false);


--
-- Name: nodes_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.nodes_id_seq', 1, false);


--
-- Name: notifications_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.notifications_id_seq', 1, false);


--
-- Name: owner_grants_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.owner_grants_id_seq', 1, false);


--
-- Name: people_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.people_id_seq', 1, false);


--
-- Name: prerequisites_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.prerequisites_id_seq', 1, false);


--
-- Name: product_languages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.product_languages_id_seq', 1, false);


--
-- Name: projects_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.projects_id_seq', 1, false);


--
-- Name: readiness_verdicts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.readiness_verdicts_id_seq', 1, false);


--
-- Name: releases_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.releases_id_seq', 1, false);


--
-- Name: reset_links_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.reset_links_id_seq', 1, false);


--
-- Name: reset_requests_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.reset_requests_id_seq', 1, false);


--
-- Name: result_attachments_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.result_attachments_id_seq', 1, false);


--
-- Name: results_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.results_id_seq', 1, false);


--
-- Name: round_languages_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_languages_id_seq', 1, false);


--
-- Name: round_parts_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_parts_id_seq', 1, false);


--
-- Name: round_prerequisites_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_prerequisites_id_seq', 1, false);


--
-- Name: round_progress_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_progress_id_seq', 1, false);


--
-- Name: round_scope_checks_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_scope_checks_id_seq', 1, false);


--
-- Name: round_scope_nodes_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_scope_nodes_id_seq', 1, false);


--
-- Name: round_views_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.round_views_id_seq', 1, false);


--
-- Name: rounds_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.rounds_id_seq', 1, false);


--
-- Name: security_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.security_events_id_seq', 1, false);


--
-- Name: setup_codes_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.setup_codes_id_seq', 1, false);


--
-- Name: sign_up_links_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.sign_up_links_id_seq', 1, false);


--
-- Name: step_results_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.step_results_id_seq', 1, false);


--
-- Name: steps_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.steps_id_seq', 1, false);


--
-- Name: tickets_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.tickets_id_seq', 1, false);


--
-- Name: timeline_events_id_seq; Type: SEQUENCE SET; Schema: public; Owner: -
--

SELECT pg_catalog.setval('public.timeline_events_id_seq', 1, false);


--
-- Name: accounts pk_accounts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT pk_accounts PRIMARY KEY (id);


--
-- Name: agent_tokens pk_agent_tokens; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_tokens
    ADD CONSTRAINT pk_agent_tokens PRIMARY KEY (id);


--
-- Name: attachments pk_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT pk_attachments PRIMARY KEY (id);


--
-- Name: change_reasons pk_change_reasons; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.change_reasons
    ADD CONSTRAINT pk_change_reasons PRIMARY KEY (code);


--
-- Name: check_event_languages pk_check_event_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages
    ADD CONSTRAINT pk_check_event_languages PRIMARY KEY (id);


--
-- Name: check_events pk_check_events; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events
    ADD CONSTRAINT pk_check_events PRIMARY KEY (id);


--
-- Name: check_languages pk_check_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages
    ADD CONSTRAINT pk_check_languages PRIMARY KEY (id);


--
-- Name: check_patterns pk_check_patterns; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT pk_check_patterns PRIMARY KEY (id);


--
-- Name: check_states pk_check_states; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_states
    ADD CONSTRAINT pk_check_states PRIMARY KEY (round_id, check_id);

ALTER TABLE public.check_states CLUSTER ON pk_check_states;


--
-- Name: check_types pk_check_types; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_types
    ADD CONSTRAINT pk_check_types PRIMARY KEY (code);


--
-- Name: check_versions pk_check_versions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT pk_check_versions PRIMARY KEY (id);


--
-- Name: checks pk_checks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT pk_checks PRIMARY KEY (id);


--
-- Name: close_reasons pk_close_reasons; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.close_reasons
    ADD CONSTRAINT pk_close_reasons PRIMARY KEY (code);


--
-- Name: draft_batches pk_draft_batches; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches
    ADD CONSTRAINT pk_draft_batches PRIMARY KEY (id);


--
-- Name: draft_checks pk_draft_checks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks
    ADD CONSTRAINT pk_draft_checks PRIMARY KEY (id);


--
-- Name: email_confirmations pk_email_confirmations; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_confirmations
    ADD CONSTRAINT pk_email_confirmations PRIMARY KEY (id);


--
-- Name: environments pk_environments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.environments
    ADD CONSTRAINT pk_environments PRIMARY KEY (id);


--
-- Name: event_attachments pk_event_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments
    ADD CONSTRAINT pk_event_attachments PRIMARY KEY (id);


--
-- Name: invitations pk_invitations; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT pk_invitations PRIMARY KEY (id);


--
-- Name: mail_servers pk_mail_servers; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mail_servers
    ADD CONSTRAINT pk_mail_servers PRIMARY KEY (id);


--
-- Name: membership_roles pk_membership_roles; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.membership_roles
    ADD CONSTRAINT pk_membership_roles PRIMARY KEY (id);


--
-- Name: memberships pk_memberships; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT pk_memberships PRIMARY KEY (id);


--
-- Name: messages pk_messages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT pk_messages PRIMARY KEY (id);


--
-- Name: nodes pk_nodes; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT pk_nodes PRIMARY KEY (id);


--
-- Name: notifications pk_notifications; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT pk_notifications PRIMARY KEY (id);


--
-- Name: owner_grants pk_owner_grants; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.owner_grants
    ADD CONSTRAINT pk_owner_grants PRIMARY KEY (id);


--
-- Name: people pk_people; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.people
    ADD CONSTRAINT pk_people PRIMARY KEY (id);


--
-- Name: prerequisites pk_prerequisites; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT pk_prerequisites PRIMARY KEY (id);


--
-- Name: priorities pk_priorities; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.priorities
    ADD CONSTRAINT pk_priorities PRIMARY KEY (code);


--
-- Name: product_languages pk_product_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_languages
    ADD CONSTRAINT pk_product_languages PRIMARY KEY (id);


--
-- Name: project_counters pk_project_counters; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.project_counters
    ADD CONSTRAINT pk_project_counters PRIMARY KEY (project_id, scope);


--
-- Name: projects pk_projects; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT pk_projects PRIMARY KEY (id);


--
-- Name: readiness_verdicts pk_readiness_verdicts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts
    ADD CONSTRAINT pk_readiness_verdicts PRIMARY KEY (id);


--
-- Name: releases pk_releases; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases
    ADD CONSTRAINT pk_releases PRIMARY KEY (id);


--
-- Name: repeat_keys pk_repeat_keys; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.repeat_keys
    ADD CONSTRAINT pk_repeat_keys PRIMARY KEY (person_id, key);


--
-- Name: reset_links pk_reset_links; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_links
    ADD CONSTRAINT pk_reset_links PRIMARY KEY (id);


--
-- Name: reset_requests pk_reset_requests; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_requests
    ADD CONSTRAINT pk_reset_requests PRIMARY KEY (id);


--
-- Name: result_attachments pk_result_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments
    ADD CONSTRAINT pk_result_attachments PRIMARY KEY (id);


--
-- Name: result_values pk_result_values; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_values
    ADD CONSTRAINT pk_result_values PRIMARY KEY (code);


--
-- Name: results pk_results; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT pk_results PRIMARY KEY (id);


--
-- Name: round_languages pk_round_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages
    ADD CONSTRAINT pk_round_languages PRIMARY KEY (id);


--
-- Name: round_parts pk_round_parts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT pk_round_parts PRIMARY KEY (id);


--
-- Name: round_prerequisites pk_round_prerequisites; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT pk_round_prerequisites PRIMARY KEY (id);


--
-- Name: round_progress pk_round_progress; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT pk_round_progress PRIMARY KEY (id);


--
-- Name: round_scope_checks pk_round_scope_checks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks
    ADD CONSTRAINT pk_round_scope_checks PRIMARY KEY (id);


--
-- Name: round_scope_nodes pk_round_scope_nodes; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes
    ADD CONSTRAINT pk_round_scope_nodes PRIMARY KEY (id);


--
-- Name: round_views pk_round_views; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views
    ADD CONSTRAINT pk_round_views PRIMARY KEY (id);


--
-- Name: rounds pk_rounds; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT pk_rounds PRIMARY KEY (id);


--
-- Name: security_events pk_security_events; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.security_events
    ADD CONSTRAINT pk_security_events PRIMARY KEY (id);


--
-- Name: sessions pk_sessions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT pk_sessions PRIMARY KEY (id);


--
-- Name: settings pk_settings; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.settings
    ADD CONSTRAINT pk_settings PRIMARY KEY (key);


--
-- Name: setup_codes pk_setup_codes; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.setup_codes
    ADD CONSTRAINT pk_setup_codes PRIMARY KEY (id);


--
-- Name: severities pk_severities; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.severities
    ADD CONSTRAINT pk_severities PRIMARY KEY (code);


--
-- Name: sign_in_locks pk_sign_in_locks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_in_locks
    ADD CONSTRAINT pk_sign_in_locks PRIMARY KEY (account_id);


--
-- Name: sign_up_links pk_sign_up_links; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_up_links
    ADD CONSTRAINT pk_sign_up_links PRIMARY KEY (id);


--
-- Name: step_results pk_step_results; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results
    ADD CONSTRAINT pk_step_results PRIMARY KEY (id);


--
-- Name: steps pk_steps; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.steps
    ADD CONSTRAINT pk_steps PRIMARY KEY (id);


--
-- Name: ticket_followers pk_ticket_followers; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_followers
    ADD CONSTRAINT pk_ticket_followers PRIMARY KEY (ticket_id, person_id);


--
-- Name: ticket_kinds pk_ticket_kinds; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_kinds
    ADD CONSTRAINT pk_ticket_kinds PRIMARY KEY (code);


--
-- Name: ticket_statuses pk_ticket_statuses; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_statuses
    ADD CONSTRAINT pk_ticket_statuses PRIMARY KEY (code);


--
-- Name: tickets pk_tickets; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT pk_tickets PRIMARY KEY (id);


--
-- Name: timeline_events pk_timeline_events; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT pk_timeline_events PRIMARY KEY (id);


--
-- Name: accounts uq_accounts_email; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT uq_accounts_email UNIQUE (email);


--
-- Name: accounts uq_accounts_email_off_token; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT uq_accounts_email_off_token UNIQUE (email_off_token);


--
-- Name: accounts uq_accounts_person_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT uq_accounts_person_id UNIQUE (person_id);


--
-- Name: agent_tokens uq_agent_tokens_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_tokens
    ADD CONSTRAINT uq_agent_tokens_token_hash UNIQUE (token_hash);


--
-- Name: attachments uq_attachments_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT uq_attachments_project_id_id UNIQUE (project_id, id);


--
-- Name: attachments uq_attachments_project_id_stored_name; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT uq_attachments_project_id_stored_name UNIQUE (project_id, stored_name);


--
-- Name: check_event_languages uq_check_event_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages
    ADD CONSTRAINT uq_check_event_languages UNIQUE (check_event_id, product_language_id);


--
-- Name: check_events uq_check_events_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events
    ADD CONSTRAINT uq_check_events_project_id_id UNIQUE (project_id, id);


--
-- Name: check_languages uq_check_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages
    ADD CONSTRAINT uq_check_languages UNIQUE (check_id, product_language_id);


--
-- Name: check_patterns uq_check_patterns; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT uq_check_patterns UNIQUE NULLS NOT DISTINCT (check_id, environment_id, release_id);


--
-- Name: check_versions uq_check_versions_check_version; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT uq_check_versions_check_version UNIQUE (check_id, version);


--
-- Name: check_versions uq_check_versions_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT uq_check_versions_project_id_id UNIQUE (project_id, id);


--
-- Name: checks uq_checks_project_id_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT uq_checks_project_id_code UNIQUE (project_id, code);


--
-- Name: checks uq_checks_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT uq_checks_project_id_id UNIQUE (project_id, id);


--
-- Name: draft_batches uq_draft_batches_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches
    ADD CONSTRAINT uq_draft_batches_project_id_id UNIQUE (project_id, id);


--
-- Name: email_confirmations uq_email_confirmations_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_confirmations
    ADD CONSTRAINT uq_email_confirmations_token_hash UNIQUE (token_hash);


--
-- Name: environments uq_environments_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.environments
    ADD CONSTRAINT uq_environments_project_id_id UNIQUE (project_id, id);


--
-- Name: event_attachments uq_event_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments
    ADD CONSTRAINT uq_event_attachments UNIQUE (event_id, attachment_id);


--
-- Name: invitations uq_invitations_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT uq_invitations_token_hash UNIQUE (token_hash);


--
-- Name: membership_roles uq_membership_roles_membership_role; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.membership_roles
    ADD CONSTRAINT uq_membership_roles_membership_role UNIQUE (membership_id, role);


--
-- Name: memberships uq_memberships_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT uq_memberships_project_id_id UNIQUE (project_id, id);


--
-- Name: memberships uq_memberships_project_id_person_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT uq_memberships_project_id_person_id UNIQUE (project_id, person_id);


--
-- Name: nodes uq_nodes_project_id_code_prefix; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT uq_nodes_project_id_code_prefix UNIQUE (project_id, code_prefix);


--
-- Name: nodes uq_nodes_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT uq_nodes_project_id_id UNIQUE (project_id, id);


--
-- Name: people uq_people_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.people
    ADD CONSTRAINT uq_people_key UNIQUE (key);


--
-- Name: prerequisites uq_prerequisites_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT uq_prerequisites_project_id_id UNIQUE (project_id, id);


--
-- Name: product_languages uq_product_languages_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_languages
    ADD CONSTRAINT uq_product_languages_project_id_id UNIQUE (project_id, id);


--
-- Name: projects uq_projects_slug; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT uq_projects_slug UNIQUE (slug);


--
-- Name: readiness_verdicts uq_readiness_verdicts_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts
    ADD CONSTRAINT uq_readiness_verdicts_project_id_id UNIQUE (project_id, id);


--
-- Name: releases uq_releases_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases
    ADD CONSTRAINT uq_releases_project_id_id UNIQUE (project_id, id);


--
-- Name: reset_links uq_reset_links_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_links
    ADD CONSTRAINT uq_reset_links_token_hash UNIQUE (token_hash);


--
-- Name: result_attachments uq_result_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments
    ADD CONSTRAINT uq_result_attachments UNIQUE (result_id, attachment_id);


--
-- Name: results uq_results_id_round; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT uq_results_id_round UNIQUE (project_id, id, round_id);


--
-- Name: results uq_results_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT uq_results_project_id_id UNIQUE (project_id, id);


--
-- Name: round_languages uq_round_languages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages
    ADD CONSTRAINT uq_round_languages UNIQUE (round_id, product_language_id);


--
-- Name: round_parts uq_round_parts_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT uq_round_parts_project_id_id UNIQUE (project_id, id);


--
-- Name: round_prerequisites uq_round_prerequisites; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT uq_round_prerequisites UNIQUE (round_id, prerequisite_id);


--
-- Name: round_progress uq_round_progress; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT uq_round_progress UNIQUE NULLS NOT DISTINCT (round_id, node_id, holder_id, part_id);


--
-- Name: round_scope_checks uq_round_scope_checks; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks
    ADD CONSTRAINT uq_round_scope_checks UNIQUE (round_id, check_id);


--
-- Name: round_scope_nodes uq_round_scope_nodes; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes
    ADD CONSTRAINT uq_round_scope_nodes UNIQUE (round_id, node_id);


--
-- Name: round_views uq_round_views_project_person; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views
    ADD CONSTRAINT uq_round_views_project_person UNIQUE (project_id, person_id);


--
-- Name: rounds uq_rounds_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT uq_rounds_project_id_id UNIQUE (project_id, id);


--
-- Name: rounds uq_rounds_project_id_number; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT uq_rounds_project_id_number UNIQUE (project_id, number);


--
-- Name: sign_up_links uq_sign_up_links_token_hash; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_up_links
    ADD CONSTRAINT uq_sign_up_links_token_hash UNIQUE (token_hash);


--
-- Name: step_results uq_step_results_result_step; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results
    ADD CONSTRAINT uq_step_results_result_step UNIQUE (result_id, step_no);


--
-- Name: steps uq_steps_version_step; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.steps
    ADD CONSTRAINT uq_steps_version_step UNIQUE (check_version_id, step_no);


--
-- Name: ticket_kinds uq_ticket_kinds_prefix; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_kinds
    ADD CONSTRAINT uq_ticket_kinds_prefix UNIQUE (prefix);


--
-- Name: tickets uq_tickets_project_id_code; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT uq_tickets_project_id_code UNIQUE (project_id, code);


--
-- Name: tickets uq_tickets_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT uq_tickets_project_id_id UNIQUE (project_id, id);


--
-- Name: timeline_events uq_timeline_events_project_id_id; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT uq_timeline_events_project_id_id UNIQUE (project_id, id);


--
-- Name: ix_attachments_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_attachments_project_id ON public.attachments USING btree (project_id);


--
-- Name: ix_check_event_languages_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_event_languages_project_id ON public.check_event_languages USING btree (project_id);


--
-- Name: ix_check_events_check_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_events_check_at ON public.check_events USING btree (check_id, at, id);


--
-- Name: ix_check_events_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_events_project_id ON public.check_events USING btree (project_id);


--
-- Name: ix_check_languages_language; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_languages_language ON public.check_languages USING btree (product_language_id);


--
-- Name: ix_check_languages_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_languages_project_id ON public.check_languages USING btree (project_id);


--
-- Name: ix_check_patterns_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_patterns_project_id ON public.check_patterns USING btree (project_id);


--
-- Name: ix_check_patterns_window; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_patterns_window ON public.check_patterns USING btree (environment_id, release_id, rank);


--
-- Name: ix_check_states_check_tested; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_states_check_tested ON public.check_states USING btree (check_id, tested_at);


--
-- Name: ix_check_states_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_states_project_id ON public.check_states USING btree (project_id);


--
-- Name: ix_check_states_result; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_check_states_result ON public.check_states USING btree (result_id);


--
-- Name: ix_check_states_round_node; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_states_round_node ON public.check_states USING btree (round_id, node_id);


--
-- Name: ix_check_states_round_outcome; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_states_round_outcome ON public.check_states USING btree (round_id, outcome, tested_at);


--
-- Name: ix_check_states_round_tested; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_states_round_tested ON public.check_states USING btree (round_id, tested_at, result_id);


--
-- Name: ix_check_versions_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_check_versions_project_id ON public.check_versions USING btree (project_id);


--
-- Name: ix_checks_node_sort; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_checks_node_sort ON public.checks USING btree (node_id, sort_order);


--
-- Name: ix_checks_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_checks_project_id ON public.checks USING btree (project_id);


--
-- Name: ix_checks_related_ticket_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_checks_related_ticket_id ON public.checks USING btree (related_ticket_id);


--
-- Name: ix_draft_batches_agent; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_draft_batches_agent ON public.draft_batches USING btree (project_id, agent_id);


--
-- Name: ix_draft_batches_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_draft_batches_project_id ON public.draft_batches USING btree (project_id);


--
-- Name: ix_draft_checks_batch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_draft_checks_batch ON public.draft_checks USING btree (project_id, batch_id);


--
-- Name: ix_draft_checks_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_draft_checks_project_id ON public.draft_checks USING btree (project_id);


--
-- Name: ix_email_confirmations_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_confirmations_account_id ON public.email_confirmations USING btree (account_id);


--
-- Name: ix_environments_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_environments_project_id ON public.environments USING btree (project_id);


--
-- Name: ix_event_attachments_attachment_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_attachments_attachment_id ON public.event_attachments USING btree (attachment_id);


--
-- Name: ix_event_attachments_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_event_attachments_project_id ON public.event_attachments USING btree (project_id);


--
-- Name: ix_invitations_invited_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_invitations_invited_id ON public.invitations USING btree (invited_id);


--
-- Name: ix_invitations_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_invitations_project_id ON public.invitations USING btree (project_id);


--
-- Name: ix_membership_roles_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_membership_roles_project_id ON public.membership_roles USING btree (project_id);


--
-- Name: ix_memberships_person_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_memberships_person_id ON public.memberships USING btree (person_id);


--
-- Name: ix_memberships_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_memberships_project_id ON public.memberships USING btree (project_id);


--
-- Name: ix_messages_due; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_messages_due ON public.messages USING btree (next_try_at) WHERE (failed_at IS NULL);


--
-- Name: ix_nodes_parent_sort; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_nodes_parent_sort ON public.nodes USING btree (parent_id, sort_order);


--
-- Name: ix_nodes_path; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_nodes_path ON public.nodes USING btree (path);


--
-- Name: ix_nodes_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_nodes_project_id ON public.nodes USING btree (project_id);


--
-- Name: ix_notifications_person_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_person_id ON public.notifications USING btree (person_id, id);


--
-- Name: ix_notifications_recent; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_recent ON public.notifications USING btree (person_id, created_at);


--
-- Name: ix_notifications_unread; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_unread ON public.notifications USING btree (person_id, id) INCLUDE (project_id, kind) WHERE (read_at IS NULL);


--
-- Name: ix_owner_grants_person_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_owner_grants_person_id ON public.owner_grants USING btree (person_id);


--
-- Name: ix_owner_grants_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_owner_grants_project_id ON public.owner_grants USING btree (project_id);


--
-- Name: ix_people_owner_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_people_owner_id ON public.people USING btree (owner_id);


--
-- Name: ix_prerequisites_node; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prerequisites_node ON public.prerequisites USING btree (node_id, sort_order);


--
-- Name: ix_prerequisites_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_prerequisites_project_id ON public.prerequisites USING btree (project_id);


--
-- Name: ix_product_languages_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_product_languages_project_id ON public.product_languages USING btree (project_id);


--
-- Name: ix_project_counters_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_project_counters_project_id ON public.project_counters USING btree (project_id);


--
-- Name: ix_readiness_verdicts_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_readiness_verdicts_project_id ON public.readiness_verdicts USING btree (project_id);


--
-- Name: ix_readiness_verdicts_release; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_readiness_verdicts_release ON public.readiness_verdicts USING btree (release_id, given_at);


--
-- Name: ix_releases_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_releases_project_id ON public.releases USING btree (project_id);


--
-- Name: ix_repeat_keys_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_repeat_keys_created_at ON public.repeat_keys USING btree (created_at);


--
-- Name: ix_reset_links_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_reset_links_account_id ON public.reset_links USING btree (account_id);


--
-- Name: ix_reset_requests_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_reset_requests_account_id ON public.reset_requests USING btree (account_id);


--
-- Name: ix_result_attachments_attachment_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_result_attachments_attachment_id ON public.result_attachments USING btree (attachment_id);


--
-- Name: ix_result_attachments_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_result_attachments_project_id ON public.result_attachments USING btree (project_id);


--
-- Name: ix_results_blocked_by_ticket_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_results_blocked_by_ticket_id ON public.results USING btree (blocked_by_ticket_id);


--
-- Name: ix_results_check; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_results_check ON public.results USING btree (check_id, round_id);


--
-- Name: ix_results_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_results_project_id ON public.results USING btree (project_id);


--
-- Name: ix_results_tester_round; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_results_tester_round ON public.results USING btree (tester_id, round_id);


--
-- Name: ix_round_languages_language; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_languages_language ON public.round_languages USING btree (product_language_id);


--
-- Name: ix_round_languages_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_languages_project_id ON public.round_languages USING btree (project_id);


--
-- Name: ix_round_parts_class; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_parts_class ON public.round_parts USING btree (round_id, holder_id, act, done_by) WHERE ((kept_part_id IS NULL) AND (holder_id IS NOT NULL));


--
-- Name: ix_round_parts_ends; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_round_parts_ends ON public.round_parts USING btree (ends_part_id) WHERE (ends_part_id IS NOT NULL);


--
-- Name: ix_round_parts_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_parts_project_id ON public.round_parts USING btree (project_id);


--
-- Name: ix_round_parts_round; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_parts_round ON public.round_parts USING btree (round_id, id);


--
-- Name: ix_round_prerequisites_prerequisite_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_prerequisites_prerequisite_id ON public.round_prerequisites USING btree (prerequisite_id);


--
-- Name: ix_round_prerequisites_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_prerequisites_project_id ON public.round_prerequisites USING btree (project_id);


--
-- Name: ix_round_progress_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_progress_project_id ON public.round_progress USING btree (project_id);


--
-- Name: ix_round_scope_checks_check; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_scope_checks_check ON public.round_scope_checks USING btree (check_id);


--
-- Name: ix_round_scope_checks_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_scope_checks_project_id ON public.round_scope_checks USING btree (project_id);


--
-- Name: ix_round_scope_nodes_node; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_scope_nodes_node ON public.round_scope_nodes USING btree (node_id);


--
-- Name: ix_round_scope_nodes_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_scope_nodes_project_id ON public.round_scope_nodes USING btree (project_id);


--
-- Name: ix_round_views_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_round_views_project_id ON public.round_views USING btree (project_id);


--
-- Name: ix_rounds_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_rounds_project_id ON public.rounds USING btree (project_id);


--
-- Name: ix_security_events_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_security_events_at ON public.security_events USING btree (at);


--
-- Name: ix_security_events_done_by; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_security_events_done_by ON public.security_events USING btree (done_by, id);


--
-- Name: ix_security_events_failed_sign_in_ip; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_security_events_failed_sign_in_ip ON public.security_events USING btree (ip, at) WHERE ((event_type)::text = ANY ((ARRAY['sign_in_failed'::character varying, 'sign_in_locked'::character varying])::text[]));


--
-- Name: ix_security_events_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_security_events_project_id ON public.security_events USING btree (project_id, id);


--
-- Name: ix_sessions_account_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_sessions_account_id ON public.sessions USING btree (account_id);


--
-- Name: ix_step_results_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_step_results_project_id ON public.step_results USING btree (project_id);


--
-- Name: ix_steps_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_steps_project_id ON public.steps USING btree (project_id);


--
-- Name: ix_ticket_followers_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_ticket_followers_project_id ON public.ticket_followers USING btree (project_id);


--
-- Name: ix_tickets_assignee_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_assignee_id ON public.tickets USING btree (assignee_id);


--
-- Name: ix_tickets_bugs_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_bugs_created ON public.tickets USING btree (project_id, created_at) INCLUDE (found_in_release_id, opened_by_result_id) WHERE ((kind)::text = 'bug'::text);


--
-- Name: ix_tickets_check; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_check ON public.tickets USING btree (check_id);


--
-- Name: ix_tickets_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_created ON public.tickets USING btree (project_id, created_at);


--
-- Name: ix_tickets_duplicate_of_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_duplicate_of_id ON public.tickets USING btree (duplicate_of_id);


--
-- Name: ix_tickets_fixed_closed; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_fixed_closed ON public.tickets USING btree (project_id, closed_at) WHERE ((close_reason)::text = 'fixed'::text);


--
-- Name: ix_tickets_found_round; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_found_round ON public.tickets USING btree (project_id, found_round_id);


--
-- Name: ix_tickets_kind_closed; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_kind_closed ON public.tickets USING btree (kind, closed_at);


--
-- Name: ix_tickets_kind_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_kind_status ON public.tickets USING btree (kind, status);


--
-- Name: ix_tickets_node; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_node ON public.tickets USING btree (node_id);


--
-- Name: ix_tickets_open_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_open_created ON public.tickets USING btree (project_id, created_at) WHERE (status IN ('new', 'needs_info', 'in_progress', 'awaiting_retest', 'reopened'));


--
-- Name: ix_tickets_opened_by_result_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_opened_by_result_id ON public.tickets USING btree (opened_by_result_id);


--
-- Name: ix_tickets_parent; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_parent ON public.tickets USING btree (parent_ticket_id);


--
-- Name: ix_tickets_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_project_id ON public.tickets USING btree (project_id);


--
-- Name: ix_tickets_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_tickets_status ON public.tickets USING btree (status);


--
-- Name: ix_timeline_events_created; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_timeline_events_created ON public.timeline_events USING btree (created_at);


--
-- Name: ix_timeline_events_project_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_timeline_events_project_id ON public.timeline_events USING btree (project_id);


--
-- Name: ix_timeline_events_ticket; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_timeline_events_ticket ON public.timeline_events USING btree (ticket_id, id);


--
-- Name: uq_agent_tokens_one_active; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_agent_tokens_one_active ON public.agent_tokens USING btree (agent_id) WHERE (revoked_at IS NULL);


--
-- Name: uq_environments_project_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_environments_project_name ON public.environments USING btree (project_id, lower((name)::text));


--
-- Name: uq_product_languages_project_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_product_languages_project_name ON public.product_languages USING btree (project_id, lower((name)::text));


--
-- Name: uq_releases_project_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_releases_project_name ON public.releases USING btree (project_id, lower((name)::text));


--
-- Name: uq_results_latest; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_results_latest ON public.results USING btree (round_id, check_id, COALESCE(product_language_id, 0)) WHERE is_latest;


--
-- Name: check_event_languages trg_check_event_languages_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_check_event_languages_append_only BEFORE DELETE OR UPDATE ON public.check_event_languages FOR EACH ROW EXECUTE FUNCTION public.forbid_change();


--
-- Name: check_event_languages trg_check_event_languages_no_truncate; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_check_event_languages_no_truncate BEFORE TRUNCATE ON public.check_event_languages FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_change();


--
-- Name: check_events trg_check_events_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_check_events_append_only BEFORE DELETE OR UPDATE ON public.check_events FOR EACH ROW EXECUTE FUNCTION public.forbid_change();


--
-- Name: check_events trg_check_events_no_truncate; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_check_events_no_truncate BEFORE TRUNCATE ON public.check_events FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_change();


--
-- Name: round_parts trg_round_parts_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_round_parts_append_only BEFORE DELETE OR UPDATE ON public.round_parts FOR EACH ROW EXECUTE FUNCTION public.forbid_change();


--
-- Name: round_parts trg_round_parts_no_truncate; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_round_parts_no_truncate BEFORE TRUNCATE ON public.round_parts FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_change();


--
-- Name: security_events trg_security_events_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_security_events_append_only BEFORE DELETE OR UPDATE ON public.security_events FOR EACH ROW EXECUTE FUNCTION public.security_events_guard();


--
-- Name: security_events trg_security_events_no_truncate; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_security_events_no_truncate BEFORE TRUNCATE ON public.security_events FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_change();


--
-- Name: timeline_events trg_timeline_events_append_only; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_timeline_events_append_only BEFORE DELETE OR UPDATE ON public.timeline_events FOR EACH ROW EXECUTE FUNCTION public.forbid_change();


--
-- Name: timeline_events trg_timeline_events_no_truncate; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_timeline_events_no_truncate BEFORE TRUNCATE ON public.timeline_events FOR EACH STATEMENT EXECUTE FUNCTION public.forbid_change();


--
-- Name: accounts fk_accounts_last_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT fk_accounts_last_project_id FOREIGN KEY (last_project_id) REFERENCES public.projects(id);


--
-- Name: accounts fk_accounts_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.accounts
    ADD CONSTRAINT fk_accounts_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: agent_tokens fk_agent_tokens_agent_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.agent_tokens
    ADD CONSTRAINT fk_agent_tokens_agent_id FOREIGN KEY (agent_id) REFERENCES public.people(id);


--
-- Name: attachments fk_attachments_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT fk_attachments_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: attachments fk_attachments_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.attachments
    ADD CONSTRAINT fk_attachments_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_event_languages fk_check_event_languages_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages
    ADD CONSTRAINT fk_check_event_languages_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_event_languages fk_check_event_languages_project_id_check_event_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages
    ADD CONSTRAINT fk_check_event_languages_project_id_check_event_id FOREIGN KEY (project_id, check_event_id) REFERENCES public.check_events(project_id, id);


--
-- Name: check_event_languages fk_check_event_languages_project_id_product_language_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_event_languages
    ADD CONSTRAINT fk_check_event_languages_project_id_product_language_id FOREIGN KEY (project_id, product_language_id) REFERENCES public.product_languages(project_id, id);


--
-- Name: check_events fk_check_events_done_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events
    ADD CONSTRAINT fk_check_events_done_by FOREIGN KEY (done_by) REFERENCES public.people(id);


--
-- Name: check_events fk_check_events_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events
    ADD CONSTRAINT fk_check_events_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_events fk_check_events_project_id_check_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_events
    ADD CONSTRAINT fk_check_events_project_id_check_id FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: check_languages fk_check_languages_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages
    ADD CONSTRAINT fk_check_languages_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_languages fk_check_languages_project_id_checks; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages
    ADD CONSTRAINT fk_check_languages_project_id_checks FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: check_languages fk_check_languages_project_id_product_languages; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_languages
    ADD CONSTRAINT fk_check_languages_project_id_product_languages FOREIGN KEY (project_id, product_language_id) REFERENCES public.product_languages(project_id, id);


--
-- Name: check_patterns fk_check_patterns_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT fk_check_patterns_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_patterns fk_check_patterns_project_id_checks; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT fk_check_patterns_project_id_checks FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: check_patterns fk_check_patterns_project_id_environments; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT fk_check_patterns_project_id_environments FOREIGN KEY (project_id, environment_id) REFERENCES public.environments(project_id, id);


--
-- Name: check_patterns fk_check_patterns_project_id_releases; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_patterns
    ADD CONSTRAINT fk_check_patterns_project_id_releases FOREIGN KEY (project_id, release_id) REFERENCES public.releases(project_id, id);


--
-- Name: check_states fk_check_states_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_states
    ADD CONSTRAINT fk_check_states_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_states fk_check_states_project_id_checks; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_states
    ADD CONSTRAINT fk_check_states_project_id_checks FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: check_states fk_check_states_project_id_results; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_states
    ADD CONSTRAINT fk_check_states_project_id_results FOREIGN KEY (project_id, result_id) REFERENCES public.results(project_id, id);


--
-- Name: check_states fk_check_states_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_states
    ADD CONSTRAINT fk_check_states_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: check_versions fk_check_versions_change_reason; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT fk_check_versions_change_reason FOREIGN KEY (change_reason) REFERENCES public.change_reasons(code);


--
-- Name: check_versions fk_check_versions_check_type; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT fk_check_versions_check_type FOREIGN KEY (check_type) REFERENCES public.check_types(code);


--
-- Name: check_versions fk_check_versions_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT fk_check_versions_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: check_versions fk_check_versions_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT fk_check_versions_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: check_versions fk_check_versions_project_id_check_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.check_versions
    ADD CONSTRAINT fk_check_versions_project_id_check_id FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: checks fk_checks_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT fk_checks_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: checks fk_checks_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT fk_checks_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: checks fk_checks_project_id_node_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT fk_checks_project_id_node_id FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: checks fk_checks_project_id_related_ticket_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.checks
    ADD CONSTRAINT fk_checks_project_id_related_ticket_id FOREIGN KEY (project_id, related_ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: draft_batches fk_draft_batches_agent_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches
    ADD CONSTRAINT fk_draft_batches_agent_id FOREIGN KEY (agent_id) REFERENCES public.people(id);


--
-- Name: draft_batches fk_draft_batches_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches
    ADD CONSTRAINT fk_draft_batches_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: draft_batches fk_draft_batches_project_id_node_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_batches
    ADD CONSTRAINT fk_draft_batches_project_id_node_id FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: draft_checks fk_draft_checks_check_type; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks
    ADD CONSTRAINT fk_draft_checks_check_type FOREIGN KEY (check_type) REFERENCES public.check_types(code);


--
-- Name: draft_checks fk_draft_checks_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks
    ADD CONSTRAINT fk_draft_checks_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: draft_checks fk_draft_checks_project_id_batch_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks
    ADD CONSTRAINT fk_draft_checks_project_id_batch_id FOREIGN KEY (project_id, batch_id) REFERENCES public.draft_batches(project_id, id) ON DELETE CASCADE;


--
-- Name: draft_checks fk_draft_checks_project_id_related_ticket_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.draft_checks
    ADD CONSTRAINT fk_draft_checks_project_id_related_ticket_id FOREIGN KEY (project_id, related_ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: email_confirmations fk_email_confirmations_account_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_confirmations
    ADD CONSTRAINT fk_email_confirmations_account_id FOREIGN KEY (account_id) REFERENCES public.accounts(id);


--
-- Name: environments fk_environments_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.environments
    ADD CONSTRAINT fk_environments_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: environments fk_environments_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.environments
    ADD CONSTRAINT fk_environments_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: event_attachments fk_event_attachments_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments
    ADD CONSTRAINT fk_event_attachments_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: event_attachments fk_event_attachments_project_id_attachment_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments
    ADD CONSTRAINT fk_event_attachments_project_id_attachment_id FOREIGN KEY (project_id, attachment_id) REFERENCES public.attachments(project_id, id);


--
-- Name: event_attachments fk_event_attachments_project_id_event_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.event_attachments
    ADD CONSTRAINT fk_event_attachments_project_id_event_id FOREIGN KEY (project_id, event_id) REFERENCES public.timeline_events(project_id, id);


--
-- Name: invitations fk_invitations_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT fk_invitations_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: invitations fk_invitations_invited_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT fk_invitations_invited_id FOREIGN KEY (invited_id) REFERENCES public.people(id);


--
-- Name: invitations fk_invitations_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT fk_invitations_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: invitations fk_invitations_used_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.invitations
    ADD CONSTRAINT fk_invitations_used_by FOREIGN KEY (used_by) REFERENCES public.people(id);


--
-- Name: membership_roles fk_membership_roles_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.membership_roles
    ADD CONSTRAINT fk_membership_roles_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: membership_roles fk_membership_roles_project_id_membership_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.membership_roles
    ADD CONSTRAINT fk_membership_roles_project_id_membership_id FOREIGN KEY (project_id, membership_id) REFERENCES public.memberships(project_id, id);


--
-- Name: memberships fk_memberships_away_set_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT fk_memberships_away_set_by FOREIGN KEY (away_set_by) REFERENCES public.people(id);


--
-- Name: memberships fk_memberships_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT fk_memberships_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: memberships fk_memberships_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.memberships
    ADD CONSTRAINT fk_memberships_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: messages fk_messages_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT fk_messages_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: nodes fk_nodes_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT fk_nodes_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: nodes fk_nodes_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT fk_nodes_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: nodes fk_nodes_project_id_parent_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT fk_nodes_project_id_parent_id FOREIGN KEY (project_id, parent_id) REFERENCES public.nodes(project_id, id);


--
-- Name: nodes fk_nodes_updated_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.nodes
    ADD CONSTRAINT fk_nodes_updated_by FOREIGN KEY (updated_by) REFERENCES public.people(id);


--
-- Name: notifications fk_notifications_done_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT fk_notifications_done_by FOREIGN KEY (done_by) REFERENCES public.people(id);


--
-- Name: notifications fk_notifications_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT fk_notifications_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: notifications fk_notifications_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT fk_notifications_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: owner_grants fk_owner_grants_granted_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.owner_grants
    ADD CONSTRAINT fk_owner_grants_granted_by FOREIGN KEY (granted_by) REFERENCES public.people(id);


--
-- Name: owner_grants fk_owner_grants_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.owner_grants
    ADD CONSTRAINT fk_owner_grants_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: owner_grants fk_owner_grants_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.owner_grants
    ADD CONSTRAINT fk_owner_grants_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: people fk_people_owner_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.people
    ADD CONSTRAINT fk_people_owner_id FOREIGN KEY (owner_id) REFERENCES public.people(id);


--
-- Name: prerequisites fk_prerequisites_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT fk_prerequisites_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: prerequisites fk_prerequisites_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT fk_prerequisites_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: prerequisites fk_prerequisites_project_id_node_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT fk_prerequisites_project_id_node_id FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: product_languages fk_product_languages_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_languages
    ADD CONSTRAINT fk_product_languages_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: product_languages fk_product_languages_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.product_languages
    ADD CONSTRAINT fk_product_languages_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_counters fk_project_counters_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.project_counters
    ADD CONSTRAINT fk_project_counters_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: readiness_verdicts fk_readiness_verdicts_given_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts
    ADD CONSTRAINT fk_readiness_verdicts_given_by FOREIGN KEY (given_by) REFERENCES public.people(id);


--
-- Name: readiness_verdicts fk_readiness_verdicts_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts
    ADD CONSTRAINT fk_readiness_verdicts_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: readiness_verdicts fk_readiness_verdicts_project_id_releases; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.readiness_verdicts
    ADD CONSTRAINT fk_readiness_verdicts_project_id_releases FOREIGN KEY (project_id, release_id) REFERENCES public.releases(project_id, id);


--
-- Name: releases fk_releases_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases
    ADD CONSTRAINT fk_releases_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: releases fk_releases_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases
    ADD CONSTRAINT fk_releases_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: releases fk_releases_released_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.releases
    ADD CONSTRAINT fk_releases_released_by FOREIGN KEY (released_by) REFERENCES public.people(id);


--
-- Name: repeat_keys fk_repeat_keys_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.repeat_keys
    ADD CONSTRAINT fk_repeat_keys_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: reset_links fk_reset_links_account_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_links
    ADD CONSTRAINT fk_reset_links_account_id FOREIGN KEY (account_id) REFERENCES public.accounts(id);


--
-- Name: reset_links fk_reset_links_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_links
    ADD CONSTRAINT fk_reset_links_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: reset_requests fk_reset_requests_account_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.reset_requests
    ADD CONSTRAINT fk_reset_requests_account_id FOREIGN KEY (account_id) REFERENCES public.accounts(id);


--
-- Name: result_attachments fk_result_attachments_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments
    ADD CONSTRAINT fk_result_attachments_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: result_attachments fk_result_attachments_project_id_attachment_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments
    ADD CONSTRAINT fk_result_attachments_project_id_attachment_id FOREIGN KEY (project_id, attachment_id) REFERENCES public.attachments(project_id, id);


--
-- Name: result_attachments fk_result_attachments_project_id_result_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.result_attachments
    ADD CONSTRAINT fk_result_attachments_project_id_result_id FOREIGN KEY (project_id, result_id) REFERENCES public.results(project_id, id);


--
-- Name: results fk_results_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: results fk_results_project_id_check_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_project_id_check_id FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: results fk_results_project_id_product_languages; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_project_id_product_languages FOREIGN KEY (project_id, product_language_id) REFERENCES public.product_languages(project_id, id);


--
-- Name: results fk_results_project_id_round_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_project_id_round_id FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: results fk_results_project_id_tickets; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_project_id_tickets FOREIGN KEY (project_id, blocked_by_ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: results fk_results_result; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_result FOREIGN KEY (result) REFERENCES public.result_values(code);


--
-- Name: results fk_results_severity; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_severity FOREIGN KEY (severity) REFERENCES public.severities(code);


--
-- Name: results fk_results_tester_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.results
    ADD CONSTRAINT fk_results_tester_id FOREIGN KEY (tester_id) REFERENCES public.people(id);


--
-- Name: round_languages fk_round_languages_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages
    ADD CONSTRAINT fk_round_languages_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_languages fk_round_languages_project_id_product_languages; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages
    ADD CONSTRAINT fk_round_languages_project_id_product_languages FOREIGN KEY (project_id, product_language_id) REFERENCES public.product_languages(project_id, id);


--
-- Name: round_languages fk_round_languages_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_languages
    ADD CONSTRAINT fk_round_languages_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_parts fk_round_parts_done_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_done_by FOREIGN KEY (done_by) REFERENCES public.people(id);


--
-- Name: round_parts fk_round_parts_holder_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_holder_id FOREIGN KEY (holder_id) REFERENCES public.people(id);


--
-- Name: round_parts fk_round_parts_kept_part; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_kept_part FOREIGN KEY (project_id, kept_part_id) REFERENCES public.round_parts(project_id, id);


--
-- Name: round_parts fk_round_parts_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_parts fk_round_parts_project_id_checks; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_project_id_checks FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: round_parts fk_round_parts_project_id_nodes; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_project_id_nodes FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: round_parts fk_round_parts_project_id_round_parts; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_project_id_round_parts FOREIGN KEY (project_id, ends_part_id) REFERENCES public.round_parts(project_id, id);


--
-- Name: round_parts fk_round_parts_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_parts
    ADD CONSTRAINT fk_round_parts_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_prerequisites fk_round_prerequisites_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT fk_round_prerequisites_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_prerequisites fk_round_prerequisites_project_id_prerequisite_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT fk_round_prerequisites_project_id_prerequisite_id FOREIGN KEY (project_id, prerequisite_id) REFERENCES public.prerequisites(project_id, id);


--
-- Name: round_prerequisites fk_round_prerequisites_project_id_round_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT fk_round_prerequisites_project_id_round_id FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_prerequisites fk_round_prerequisites_ticked_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_prerequisites
    ADD CONSTRAINT fk_round_prerequisites_ticked_by FOREIGN KEY (ticked_by) REFERENCES public.people(id);


--
-- Name: round_progress fk_round_progress_holder_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT fk_round_progress_holder_id FOREIGN KEY (holder_id) REFERENCES public.people(id);


--
-- Name: round_progress fk_round_progress_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT fk_round_progress_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_progress fk_round_progress_project_id_nodes; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT fk_round_progress_project_id_nodes FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: round_progress fk_round_progress_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_progress
    ADD CONSTRAINT fk_round_progress_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_scope_checks fk_round_scope_checks_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks
    ADD CONSTRAINT fk_round_scope_checks_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_scope_checks fk_round_scope_checks_project_id_checks; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks
    ADD CONSTRAINT fk_round_scope_checks_project_id_checks FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: round_scope_checks fk_round_scope_checks_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_checks
    ADD CONSTRAINT fk_round_scope_checks_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_scope_nodes fk_round_scope_nodes_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes
    ADD CONSTRAINT fk_round_scope_nodes_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_scope_nodes fk_round_scope_nodes_project_id_nodes; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes
    ADD CONSTRAINT fk_round_scope_nodes_project_id_nodes FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: round_scope_nodes fk_round_scope_nodes_project_id_rounds; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_scope_nodes
    ADD CONSTRAINT fk_round_scope_nodes_project_id_rounds FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: round_views fk_round_views_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views
    ADD CONSTRAINT fk_round_views_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: round_views fk_round_views_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views
    ADD CONSTRAINT fk_round_views_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: round_views fk_round_views_project_id_round_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.round_views
    ADD CONSTRAINT fk_round_views_project_id_round_id FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: rounds fk_rounds_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT fk_rounds_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: rounds fk_rounds_project_id_environments; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT fk_rounds_project_id_environments FOREIGN KEY (project_id, environment_id) REFERENCES public.environments(project_id, id);


--
-- Name: rounds fk_rounds_project_id_releases; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT fk_rounds_project_id_releases FOREIGN KEY (project_id, release_id) REFERENCES public.releases(project_id, id);


--
-- Name: rounds fk_rounds_started_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.rounds
    ADD CONSTRAINT fk_rounds_started_by FOREIGN KEY (started_by) REFERENCES public.people(id);


--
-- Name: security_events fk_security_events_done_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.security_events
    ADD CONSTRAINT fk_security_events_done_by FOREIGN KEY (done_by) REFERENCES public.people(id);


--
-- Name: security_events fk_security_events_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.security_events
    ADD CONSTRAINT fk_security_events_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: security_events fk_security_events_subject_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.security_events
    ADD CONSTRAINT fk_security_events_subject_id FOREIGN KEY (subject_id) REFERENCES public.people(id);


--
-- Name: sessions fk_sessions_account_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT fk_sessions_account_id FOREIGN KEY (account_id) REFERENCES public.accounts(id);


--
-- Name: sign_in_locks fk_sign_in_locks_account_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_in_locks
    ADD CONSTRAINT fk_sign_in_locks_account_id FOREIGN KEY (account_id) REFERENCES public.accounts(id);


--
-- Name: sign_up_links fk_sign_up_links_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_up_links
    ADD CONSTRAINT fk_sign_up_links_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: sign_up_links fk_sign_up_links_used_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sign_up_links
    ADD CONSTRAINT fk_sign_up_links_used_by FOREIGN KEY (used_by) REFERENCES public.people(id);


--
-- Name: step_results fk_step_results_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results
    ADD CONSTRAINT fk_step_results_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: step_results fk_step_results_project_id_result_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results
    ADD CONSTRAINT fk_step_results_project_id_result_id FOREIGN KEY (project_id, result_id) REFERENCES public.results(project_id, id);


--
-- Name: step_results fk_step_results_result; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.step_results
    ADD CONSTRAINT fk_step_results_result FOREIGN KEY (result) REFERENCES public.result_values(code);


--
-- Name: steps fk_steps_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.steps
    ADD CONSTRAINT fk_steps_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: steps fk_steps_project_id_check_version_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.steps
    ADD CONSTRAINT fk_steps_project_id_check_version_id FOREIGN KEY (project_id, check_version_id) REFERENCES public.check_versions(project_id, id);


--
-- Name: ticket_followers fk_ticket_followers_person_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_followers
    ADD CONSTRAINT fk_ticket_followers_person_id FOREIGN KEY (person_id) REFERENCES public.people(id);


--
-- Name: ticket_followers fk_ticket_followers_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_followers
    ADD CONSTRAINT fk_ticket_followers_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: ticket_followers fk_ticket_followers_project_id_ticket_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ticket_followers
    ADD CONSTRAINT fk_ticket_followers_project_id_ticket_id FOREIGN KEY (project_id, ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: tickets fk_tickets_answer_assignee_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_answer_assignee_id FOREIGN KEY (answer_assignee_id) REFERENCES public.people(id);


--
-- Name: tickets fk_tickets_assignee_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_assignee_id FOREIGN KEY (assignee_id) REFERENCES public.people(id);


--
-- Name: tickets fk_tickets_close_reason; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_close_reason FOREIGN KEY (close_reason) REFERENCES public.close_reasons(code);


--
-- Name: tickets fk_tickets_created_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_created_by FOREIGN KEY (created_by) REFERENCES public.people(id);


--
-- Name: tickets fk_tickets_found_round_is_the_results; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_found_round_is_the_results FOREIGN KEY (project_id, opened_by_result_id, found_round_id) REFERENCES public.results(project_id, id, round_id);


--
-- Name: tickets fk_tickets_kind; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_kind FOREIGN KEY (kind) REFERENCES public.ticket_kinds(code);


--
-- Name: tickets fk_tickets_paused_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_paused_by FOREIGN KEY (paused_by) REFERENCES public.people(id);


--
-- Name: tickets fk_tickets_priority; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_priority FOREIGN KEY (priority) REFERENCES public.priorities(code);


--
-- Name: tickets fk_tickets_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: tickets fk_tickets_project_id_check_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_check_id FOREIGN KEY (project_id, check_id) REFERENCES public.checks(project_id, id);


--
-- Name: tickets fk_tickets_project_id_duplicate_of_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_duplicate_of_id FOREIGN KEY (project_id, duplicate_of_id) REFERENCES public.tickets(project_id, id);


--
-- Name: tickets fk_tickets_project_id_found_in_release_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_found_in_release_id FOREIGN KEY (project_id, found_in_release_id) REFERENCES public.releases(project_id, id);


--
-- Name: tickets fk_tickets_project_id_found_round_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_found_round_id FOREIGN KEY (project_id, found_round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: tickets fk_tickets_project_id_node_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_node_id FOREIGN KEY (project_id, node_id) REFERENCES public.nodes(project_id, id);


--
-- Name: tickets fk_tickets_project_id_opened_by_result_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_opened_by_result_id FOREIGN KEY (project_id, opened_by_result_id) REFERENCES public.results(project_id, id);


--
-- Name: tickets fk_tickets_project_id_parent_ticket_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_parent_ticket_id FOREIGN KEY (project_id, parent_ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: tickets fk_tickets_project_id_product_languages; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_product_languages FOREIGN KEY (project_id, product_language_id) REFERENCES public.product_languages(project_id, id);


--
-- Name: tickets fk_tickets_project_id_return_release_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_project_id_return_release_id FOREIGN KEY (project_id, return_release_id) REFERENCES public.releases(project_id, id);


--
-- Name: tickets fk_tickets_ready_by_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_ready_by_id FOREIGN KEY (ready_by_id) REFERENCES public.people(id);


--
-- Name: tickets fk_tickets_severity; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_severity FOREIGN KEY (severity) REFERENCES public.severities(code);


--
-- Name: tickets fk_tickets_status; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.tickets
    ADD CONSTRAINT fk_tickets_status FOREIGN KEY (status) REFERENCES public.ticket_statuses(code);


--
-- Name: timeline_events fk_timeline_events_done_by; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_done_by FOREIGN KEY (done_by) REFERENCES public.people(id);


--
-- Name: timeline_events fk_timeline_events_from_status; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_from_status FOREIGN KEY (from_status) REFERENCES public.ticket_statuses(code);


--
-- Name: timeline_events fk_timeline_events_project_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_project_id FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: timeline_events fk_timeline_events_project_id_round_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_project_id_round_id FOREIGN KEY (project_id, round_id) REFERENCES public.rounds(project_id, id);


--
-- Name: timeline_events fk_timeline_events_project_id_ticket_id; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_project_id_ticket_id FOREIGN KEY (project_id, ticket_id) REFERENCES public.tickets(project_id, id);


--
-- Name: timeline_events fk_timeline_events_to_status; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.timeline_events
    ADD CONSTRAINT fk_timeline_events_to_status FOREIGN KEY (to_status) REFERENCES public.ticket_statuses(code);
