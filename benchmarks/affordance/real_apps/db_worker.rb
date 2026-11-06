# Sandbox control and hidden state, one command per line on stdin, one JSON line back.
# Nothing the explorer perceives comes from here: `reset` is the sandbox, the rest is for the evaluator.
require 'sqlite3'
require 'json'
require 'digest'

DB = '/usr/src/redmine/sqlite/redmine.db'
SEED = '/tmp/acre-seed.db'
# bookkeeping that changes without the application's data changing
SKIP = %w[tokens user_preferences ar_internal_metadata schema_migrations sqlite_sequence].freeze

def copy(from, to)
  src = SQLite3::Database.new(from)
  dst = SQLite3::Database.new(to)
  dst.busy_timeout = 10_000
  backup = SQLite3::Backup.new(dst, 'main', src, 'main')
  backup.step(-1)
  backup.finish
  dst.close
  src.close
end

def tables(db)
  db.execute("select name from sqlite_master where type='table'").flatten - SKIP
end

$stdout.sync = true
$stdin.each_line do |line|
  cmd, arg = line.strip.split(' ', 2)
  begin
    out =
      case cmd
      when 'snapshot' then File.delete(SEED) if File.exist?(SEED); copy(DB, SEED); true
      when 'reset' then copy(SEED, DB); true
      when 'state'
        db = SQLite3::Database.new(DB, readonly: true)
        db.busy_timeout = 10_000
        state = tables(db).to_h do |t|
          rows = db.execute("select * from \"#{t}\"")
          [t, [rows.size, Digest::MD5.hexdigest(rows.to_s)]]
        end
        db.close
        state
      when 'rows'
        db = SQLite3::Database.new(DB, readonly: true)
        db.busy_timeout = 10_000
        rows = db.execute("select * from \"#{arg.gsub(/\W/, '')}\"")
        db.close
        rows
      else raise "unknown command #{cmd}"
      end
    puts JSON.generate('ok' => out)
  rescue StandardError => e
    puts JSON.generate('error' => "#{e.class}: #{e.message}")
  end
end
