import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/messages_api.dart';
import '../../core/providers.dart';
import '../../shared/glass.dart';
import '../../shared/help_sheet.dart';

/// Chat with the college coordinator team. Replies show up within a few
/// seconds while this screen is open.
class MessagesScreen extends ConsumerStatefulWidget {
  const MessagesScreen({
    super.key,
    this.pollEvery = const Duration(seconds: 5),
  });
  final Duration pollEvery;

  @override
  ConsumerState<MessagesScreen> createState() => _MessagesState();
}

class _MessagesState extends ConsumerState<MessagesScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  List<DirectMessage>? _messages;
  Timer? _poll;
  bool _sending = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _poll = Timer.periodic(widget.pollEvery, (_) => _load());
  }

  @override
  void dispose() {
    _poll?.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final msgs = await ref.read(messagesApiProvider).list();
      if (!mounted) return;
      final grew = msgs.length != (_messages?.length ?? -1);
      setState(() {
        _messages = msgs;
        _error = null;
      });
      if (grew) _toBottom();
      ref.invalidate(unreadMessagesProvider);
    } on Exception {
      if (mounted && _messages == null) {
        setState(() => _error = 'Could not load messages.');
      }
    }
  }

  void _toBottom() => WidgetsBinding.instance.addPostFrameCallback((_) {
    if (_scroll.hasClients) {
      _scroll.jumpTo(_scroll.position.maxScrollExtent);
    }
  });

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    setState(() => _sending = true);
    try {
      final sent = await ref.read(messagesApiProvider).send(text);
      _input.clear();
      setState(() => _messages = [...?_messages, sent.message]);
      _toBottom();
      if (sent.support != null && mounted) {
        await showSupportSheet(context, sent.support!);
      }
    } on Exception {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Could not send. Please try again.')),
        );
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    final msgs = _messages;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Message coordinator'),
        actions: [
          IconButton(
            tooltip: 'Get help now',
            icon: Icon(Icons.support_agent, color: scheme.error),
            onPressed: () => showHelpSheet(context),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: msgs == null
                ? Center(
                    child: _error == null
                        ? const CircularProgressIndicator()
                        : TextButton(
                            onPressed: _load,
                            child: Text('$_error Retry'),
                          ),
                  )
                : msgs.isEmpty
                ? ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      GlassPanel(
                        padding: const EdgeInsets.all(20),
                        child: Text(
                          'Questions about attendance, exams, leave or anything '
                          'else? Write to your college coordinators here. They '
                          'usually reply during college hours.\n\n'
                          'In an emergency, use "Get help now" instead.',
                          style: text.bodyMedium,
                        ),
                      ),
                    ],
                  )
                : ListView.builder(
                    controller: _scroll,
                    padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
                    itemCount: msgs.length,
                    itemBuilder: (context, i) => _Bubble(msgs[i]),
                  ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(10, 6, 10, 10),
              child: GlassPanel(
                radius: 28,
                blur: 20,
                padding: const EdgeInsets.fromLTRB(16, 4, 6, 4),
                child: Row(
                  children: [
                    Expanded(
                      child: TextField(
                        key: const ValueKey('dm-input'),
                        controller: _input,
                        minLines: 1,
                        maxLines: 5,
                        maxLength: 2000,
                        textInputAction: TextInputAction.send,
                        onSubmitted: (_) => _send(),
                        decoration: const InputDecoration(
                          hintText: 'Write to your coordinator…',
                          border: InputBorder.none,
                          enabledBorder: InputBorder.none,
                          focusedBorder: InputBorder.none,
                          filled: false,
                          counterText: '',
                        ),
                      ),
                    ),
                    IconButton.filled(
                      key: const ValueKey('dm-send'),
                      tooltip: 'Send',
                      onPressed: _sending ? null : _send,
                      icon: const Icon(Icons.arrow_upward),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble(this.m);
  final DirectMessage m;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final mine = !m.fromStaff;
    final time = TimeOfDay.fromDateTime(m.createdAt).format(context);
    final date = MaterialLocalizations.of(context)
        .formatShortMonthDay(m.createdAt);
    return Align(
      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 4),
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * 0.8,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: mine ? scheme.primary : null,
          gradient: mine ? null : Glass.fill(context),
          border: mine ? null : Border.all(color: Glass.rim(context)),
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(20),
            topRight: const Radius.circular(20),
            bottomLeft: Radius.circular(mine ? 20 : 6),
            bottomRight: Radius.circular(mine ? 6 : 20),
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (!mine)
              Text(
                m.senderName ?? 'Coordinator',
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: scheme.primary,
                ),
              ),
            Text(
              m.body,
              style: TextStyle(color: mine ? scheme.onPrimary : null),
            ),
            const SizedBox(height: 4),
            Text(
              '$date · $time',
              style: TextStyle(
                fontSize: 11,
                color: mine
                    ? scheme.onPrimary.withValues(alpha: 0.8)
                    : scheme.onSurfaceVariant,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
