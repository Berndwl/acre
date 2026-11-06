# Demo data for the sandbox. Runs once, through `rails runner`, inside the container.
admin = User.find_by_login('admin')
admin.must_change_passwd = false
admin.language = 'en'
admin.save!
Setting.default_language = 'en'
Setting.gravatar_enabled = '0'

unless Project.exists?(identifier: 'apollo')
  manager = Role.find_by_name('Manager')
  developer = Role.find_by_name('Developer')
  people = [%w[anna Anna Jansen], %w[milan Milan Bakker], %w[sara Sara Visser]].map do |login, first, last|
    u = User.new(firstname: first, lastname: last, mail: "#{login}@example.test", language: 'en')
    u.login = login
    u.password = u.password_confirmation = SecureRandom.hex(10)
    u.save!
    u
  end
  [['Apollo', 'apollo', 'Website renewal'], ['Boreas', 'boreas', 'Internal tooling']].each do |name, ident, desc|
    project = Project.new(name: name, identifier: ident, description: desc, is_public: true)
    project.tracker_ids = Tracker.pluck(:id)
    project.enabled_module_names = %w[issue_tracking time_tracking news wiki]
    project.save!
    Member.create!(project: project, user: admin, roles: [manager])
    people.each { |u| Member.create!(project: project, user: u, roles: [developer]) }
    Version.create!(project: project, name: "#{name} 1.0", status: 'open')
    subjects = ['Login page shows wrong error', 'Export to CSV misses a column', 'Update privacy statement',
                'Search is slow on large projects', 'Add a dark theme', 'Invoice date off by one day']
    subjects.each_with_index do |subject, i|
      Issue.create!(project: project, tracker: Tracker.all[i % Tracker.count], author: admin, subject: subject,
                    priority: IssuePriority.all[i % IssuePriority.count], status: IssueStatus.first,
                    assigned_to: people[i % people.size], description: "Details about: #{subject}.")
    end
    News.create!(project: project, author: admin, title: "#{name} kick-off", description: "#{name} has started.")
  end
end
puts 'seeded'
